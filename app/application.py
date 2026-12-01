"""End-to-end report orchestration and graceful task supervision."""

from __future__ import annotations

import asyncio
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Protocol, cast

from app.binance.ws_client import MarketDataPipeline
from app.exceptions import ApplicationError
from app.health import HealthStatus
from app.market.candidate_history import CandidateHistory
from app.market.metrics import InvalidMarketDataError, calculate_metrics
from app.market.selector import CandidateInput, CandidateSelector
from app.market.windowing import BucketLike, snapshot_window
from app.models import CatalogEntry
from app.notification.formatter import ReportCandidate, format_report
from app.runtime import ShutdownController, cancel_tasks
from app.scheduling.report_scheduler import ReportScheduler, next_report_at_ms


class CatalogSource(Protocol):
    @property
    def entries(self) -> tuple[CatalogEntry, ...]: ...


class ReportNotifier(Protocol):
    async def send_report(self, window_end_ms: int, text: str) -> object | None: ...


class StreamRunner(Protocol):
    async def run_forever(self, stop: asyncio.Event) -> None: ...


@dataclass(slots=True)
class PilotCounters:
    """Bounded, in-memory pilot observations; never written to disk."""

    report_attempt_count: int = 0
    report_success_count: int = 0
    insufficient_data_count: int = 0
    candidate_input_count: int = 0
    selected_candidate_count: int = 0
    last_report_latency_seconds: float | None = None


class ReportPipeline:
    """Create and deliver one verified report from a completed market window."""

    def __init__(
        self,
        *,
        catalog: CatalogSource,
        market: MarketDataPipeline,
        selector: CandidateSelector,
        notifier: ReportNotifier,
        scheduler: ReportScheduler,
        history: CandidateHistory,
        window_seconds: int,
        bucket_seconds: int,
        short_window_seconds: int,
        timezone: str,
        counters: PilotCounters | None = None,
    ) -> None:
        self.catalog = catalog
        self.market = market
        self.selector = selector
        self.notifier = notifier
        self.scheduler = scheduler
        self.history = history
        self.window_seconds = window_seconds
        self.bucket_seconds = bucket_seconds
        self.short_window_seconds = short_window_seconds
        self.timezone = timezone
        self.counters = counters or PilotCounters()

    def ingest(self, message: str | bytes | dict[str, object]) -> bool:
        return self.market.ingest(message)

    def process_available(self) -> int:
        return self.market.process_available()

    async def report(self, window_end_ms: int, *, triggered_at: float | None = None) -> bool:
        """Generate and send once; incomplete windows remain eligible for a later retry."""
        self.counters.report_attempt_count += 1

        async def generate_and_send() -> bool:
            inputs = self._candidate_inputs(window_end_ms)
            self.counters.candidate_input_count = len(inputs)
            if not inputs:
                self.counters.insufficient_data_count += 1
                return False
            selected = await self.selector.select(inputs)
            self.counters.selected_candidate_count = len(selected)
            if not selected:
                self.counters.insufficient_data_count += 1
                return False
            entries = self.history.preview(selected)
            text = format_report(
                tuple(
                    ReportCandidate(
                        symbol=entry.candidate.symbol,
                        status=entry.status.value,
                        swing_5m=entry.candidate.metrics.swing_5m,
                        swing_1m=entry.candidate.metrics.swing_1m,
                        return_5m=entry.candidate.metrics.return_5m,
                        range_position=entry.candidate.metrics.range_position,
                        quote_volume_5m=entry.candidate.metrics.quote_volume_5m,
                        trade_count_5m=entry.candidate.metrics.trade_count_5m,
                        spread_percent=entry.candidate.spread_percent,
                        coverage_ratio=entry.candidate.metrics.coverage_ratio,
                        close_price=entry.candidate.metrics.close_5m,
                    )
                    for entry in entries
                ),
                window_start_ms=window_end_ms - self.window_seconds * 1000,
                window_end_ms=window_end_ms,
                scanned_count=len(self.catalog.entries),
                eligible_count=len(inputs),
                timezone=self.timezone,
            )
            sent = await self.notifier.send_report(window_end_ms, text)
            if sent is not None:
                self.history.commit(entries)
            self.counters.report_success_count += 1
            if triggered_at is not None:
                self.counters.last_report_latency_seconds = max(
                    0.0, time.monotonic() - triggered_at
                )
            return True

        return await self.scheduler.trigger(window_end_ms, generate_and_send)

    def _candidate_inputs(self, window_end_ms: int) -> tuple[CandidateInput, ...]:
        window_start_ms = window_end_ms - self.window_seconds * 1000
        inputs: list[CandidateInput] = []
        for entry in self.catalog.entries:
            snapshot = snapshot_window(
                cast(tuple[BucketLike, ...], self.market.store.snapshot(entry.symbol)),
                start_ms=window_start_ms,
                end_ms=window_end_ms,
                bucket_seconds=self.bucket_seconds,
            )
            try:
                metrics = calculate_metrics(
                    snapshot,
                    short_window_seconds=self.short_window_seconds,
                )
            except InvalidMarketDataError:
                continue
            inputs.append(CandidateInput(entry.symbol, metrics, entry.quote_volume_24h))
        return tuple(inputs)


class ApplicationRuntime:
    """Own stream/consumer/report tasks and stop them as one lifecycle."""

    def __init__(
        self,
        pipeline: ReportPipeline,
        streams: Sequence[StreamRunner],
        *,
        shutdown: ShutdownController,
        report_interval_seconds: int,
        report_grace_seconds: int,
        wall_clock_ms: Callable[[], int] = lambda: time.time_ns() // 1_000_000,
    ) -> None:
        self.pipeline = pipeline
        self.streams = tuple(streams)
        self.shutdown = shutdown
        self.report_interval_seconds = report_interval_seconds
        self.report_grace_seconds = report_grace_seconds
        self.wall_clock_ms = wall_clock_ms

    async def run(self) -> None:
        stop = self.shutdown.event
        tasks: list[asyncio.Task[object]] = [
            asyncio.create_task(self.pipeline.market.run_consumer(stop), name="market-consumer"),
            *[
                asyncio.create_task(stream.run_forever(stop), name=f"market-stream-{index}")
                for index, stream in enumerate(self.streams, start=1)
            ],
        ]
        self.pipeline.market.health.status = HealthStatus.HEALTHY
        try:
            while not stop.is_set():
                now_ms = self.wall_clock_ms()
                scheduled_ms = next_report_at_ms(
                    now_ms,
                    self.report_interval_seconds,
                    self.report_grace_seconds,
                )
                try:
                    await asyncio.wait_for(
                        stop.wait(), timeout=max(0.0, (scheduled_ms - now_ms) / 1000)
                    )
                    break
                except TimeoutError:
                    window_end_ms = scheduled_ms - self.report_grace_seconds * 1000
                    try:
                        await self.pipeline.report(window_end_ms, triggered_at=time.monotonic())
                    except (ApplicationError, OSError):
                        # Adapters already update their health counters. A transient
                        # report failure must not terminate market ingestion.
                        continue
        finally:
            self.pipeline.market.health.begin_shutdown()
            stop.set()
            await cancel_tasks(tasks)
