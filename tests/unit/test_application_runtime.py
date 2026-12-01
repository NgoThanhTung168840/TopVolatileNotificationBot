from __future__ import annotations

import pytest

from app.application import ApplicationRuntime
from app.health import HealthStatus
from app.runtime import ShutdownController


class FakeMarket:
    class Health:
        status = HealthStatus.STARTING

        def begin_shutdown(self) -> None:
            self.status = HealthStatus.STOPPING

    def __init__(self) -> None:
        self.health = self.Health()

    async def run_consumer(self, stop: object) -> None:
        await stop.wait()  # type: ignore[attr-defined]


class FakePipeline:
    def __init__(self) -> None:
        self.market = FakeMarket()
        self.reports: list[int] = []

    async def report(self, window_end_ms: int, *, triggered_at: float | None = None) -> bool:
        self.reports.append(window_end_ms)
        return True


class StopStream:
    def __init__(self, shutdown: ShutdownController) -> None:
        self.shutdown = shutdown

    async def run_forever(self, stop: object) -> None:
        self.shutdown.request_stop("fake-stream-complete")


@pytest.mark.asyncio
async def test_runtime_stops_all_tasks_when_stream_requests_shutdown() -> None:
    shutdown = ShutdownController()
    pipeline = FakePipeline()
    runtime = ApplicationRuntime(
        pipeline,  # type: ignore[arg-type]
        [StopStream(shutdown)],  # type: ignore[list-item]
        shutdown=shutdown,
        report_interval_seconds=300,
        report_grace_seconds=2,
        wall_clock_ms=lambda: 0,
    )

    await runtime.run()

    assert shutdown.reason == "fake-stream-complete"
    assert pipeline.market.health.status is HealthStatus.STOPPING
