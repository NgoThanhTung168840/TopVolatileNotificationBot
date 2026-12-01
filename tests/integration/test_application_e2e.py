from __future__ import annotations

from collections.abc import Sequence
from decimal import Decimal
from typing import Any

import pytest

from app.application import ReportPipeline
from app.binance.ws_client import MarketDataPipeline
from app.market.bucket_store import BucketStore
from app.market.candidate_history import CandidateHistory
from app.market.selector import CandidateSelector
from app.models import BookTicker, CatalogEntry
from app.scheduling.report_scheduler import ReportScheduler


class FakeCatalog:
    entries = (
        CatalogEntry("AAAUSDT", "AAA", "USDT", Decimal("10000000")),
        CatalogEntry("BBBUSDT", "BBB", "USDT", Decimal("9000000")),
    )


class FakeBookClient:
    async def book_ticker(self, symbols: Sequence[str]) -> tuple[BookTicker, ...]:
        return tuple(BookTicker(symbol, Decimal("100"), Decimal("100.01")) for symbol in symbols)


class FakeNotifier:
    def __init__(self, *, failures: int = 0) -> None:
        self.failures = failures
        self.messages: list[tuple[int, str]] = []

    async def send_report(self, window_end_ms: int, text: str) -> object:
        if self.failures:
            self.failures -= 1
            raise TimeoutError("simulated Telegram outage")
        self.messages.append((window_end_ms, text))
        return object()


def closed_kline(symbol: str, second: int, high: str) -> dict[str, Any]:
    return {
        "stream": f"{symbol.lower()}@kline_1s",
        "data": {
            "e": "kline",
            "E": second * 1000 + 999,
            "k": {
                "s": symbol,
                "i": "1s",
                "x": True,
                "t": second * 1000,
                "T": second * 1000 + 999,
                "o": "100",
                "h": high,
                "l": "100",
                "c": high,
                "q": "1000",
                "n": 10,
            },
        },
    }


def build_pipeline(notifier: FakeNotifier) -> ReportPipeline:
    market = MarketDataPipeline(
        BucketStore(("AAAUSDT", "BBBUSDT"), max_buckets=10),
        queue_size=20,
    )
    selector = CandidateSelector(
        FakeBookClient(),
        minimum_coverage_ratio=Decimal("1"),
        minimum_quote_volume_24h=Decimal("5000000"),
        minimum_quote_volume_5m=Decimal("0"),
        minimum_trade_count_5m=0,
        maximum_spread_percent=Decimal("0.05"),
        preliminary_top_n=20,
        top_n=5,
    )
    return ReportPipeline(
        catalog=FakeCatalog(),
        market=market,
        selector=selector,
        notifier=notifier,
        scheduler=ReportScheduler(),
        history=CandidateHistory(),
        window_seconds=5,
        bucket_seconds=1,
        short_window_seconds=2,
        timezone="UTC",
    )


def ingest_complete_window(pipeline: ReportPipeline) -> None:
    for second in range(5):
        assert pipeline.ingest(closed_kline("AAAUSDT", second, str(101 + second)))
        assert pipeline.ingest(closed_kline("BBBUSDT", second, str(100.5 + second)))
    assert pipeline.process_available() == 10


@pytest.mark.asyncio
async def test_fake_end_to_end_sends_ranked_report_once() -> None:
    notifier = FakeNotifier()
    pipeline = build_pipeline(notifier)
    ingest_complete_window(pipeline)

    assert await pipeline.report(5_000)
    assert not await pipeline.report(5_000)

    assert len(notifier.messages) == 1
    text = notifier.messages[0][1]
    assert "AAAUSDT" in text
    assert "BBBUSDT" in text
    assert text.index("AAAUSDT") < text.index("BBBUSDT")
    assert pipeline.counters.report_success_count == 1


@pytest.mark.asyncio
async def test_incomplete_window_is_not_sent_as_normal_report() -> None:
    notifier = FakeNotifier()
    pipeline = build_pipeline(notifier)
    assert pipeline.ingest(closed_kline("AAAUSDT", 0, "101"))
    pipeline.process_available()

    assert not await pipeline.report(5_000)
    assert notifier.messages == []
    assert pipeline.counters.insufficient_data_count == 1


@pytest.mark.asyncio
async def test_failed_notification_does_not_advance_history_or_block_retry() -> None:
    notifier = FakeNotifier(failures=1)
    pipeline = build_pipeline(notifier)
    ingest_complete_window(pipeline)

    with pytest.raises(TimeoutError, match="Telegram"):
        await pipeline.report(5_000)
    assert await pipeline.report(5_000)

    assert len(notifier.messages) == 1
    assert "| NEW" in notifier.messages[0][1]
