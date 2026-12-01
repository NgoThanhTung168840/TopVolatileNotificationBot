import json
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest

from app.exceptions import BinanceUnavailableError
from app.market.metrics import WindowMetrics
from app.market.selector import CandidateInput, CandidateSelector
from app.models import BookTicker

FIXTURES = Path(__file__).parents[1] / "fixtures"


def ticker_fixture() -> tuple[BookTicker, ...]:
    payload: Any = json.loads((FIXTURES / "book_ticker.json").read_text(encoding="utf-8"))
    return tuple(BookTicker.from_payload(item) for item in payload)


def input_for(index: int) -> CandidateInput:
    symbol = f"COIN{index:02d}USDT"
    metrics = WindowMetrics(
        window_start_ms=0,
        window_end_ms=300_000,
        open_5m=Decimal("100"),
        high_5m=Decimal("105"),
        low_5m=Decimal("100"),
        close_5m=Decimal("101"),
        swing_1m=Decimal("1"),
        swing_5m=Decimal(10 - index),
        return_5m=Decimal("1"),
        range_position=Decimal("20"),
        quote_volume_5m=Decimal(1000 - index),
        trade_count_5m=100 - index,
        coverage_ratio=Decimal("1"),
        bucket_count=300,
        expected_bucket_count=300,
    )
    return CandidateInput(symbol, metrics, Decimal("10000000"))


class FixtureClient:
    def __init__(self, quotes: tuple[BookTicker, ...]) -> None:
        self.quotes = quotes
        self.requested: list[str] = []

    async def book_ticker(self, symbols: list[str]) -> tuple[BookTicker, ...]:
        self.requested = symbols
        selected = set(symbols)
        return tuple(quote for quote in self.quotes if quote.symbol in selected)


class TimeoutClient:
    async def book_ticker(self, symbols: list[str]) -> tuple[BookTicker, ...]:
        raise BinanceUnavailableError(f"timeout for {len(symbols)} symbols")


def make_selector(client: Any) -> CandidateSelector:
    return CandidateSelector(
        client,
        minimum_coverage_ratio=Decimal("0.8"),
        minimum_quote_volume_24h=Decimal("5000000"),
        maximum_spread_percent=Decimal("0.1"),
    )


@pytest.mark.asyncio
async def test_book_ticker_fixture_produces_deterministic_top_five() -> None:
    client = FixtureClient(ticker_fixture())

    selected = await make_selector(client).select([input_for(index) for index in range(1, 7)])

    assert client.requested == [f"COIN{index:02d}USDT" for index in range(1, 7)]
    assert [candidate.symbol for candidate in selected] == [
        "COIN01USDT",
        "COIN02USDT",
        "COIN03USDT",
        "COIN04USDT",
        "COIN05USDT",
    ]


@pytest.mark.asyncio
async def test_missing_book_ticker_symbol_is_excluded_without_stopping_pipeline() -> None:
    quotes = tuple(quote for quote in ticker_fixture() if quote.symbol != "COIN02USDT")

    selected = await make_selector(FixtureClient(quotes)).select(
        [input_for(index) for index in range(1, 7)]
    )

    assert "COIN02USDT" not in {candidate.symbol for candidate in selected}
    assert [candidate.symbol for candidate in selected][-1] == "COIN06USDT"


@pytest.mark.asyncio
async def test_spread_timeout_aborts_selection_instead_of_returning_unverified_top() -> None:
    with pytest.raises(BinanceUnavailableError, match="timeout"):
        await make_selector(TimeoutClient()).select([input_for(1)])


def test_current_book_ticker_contract_parses_bid_and_ask_exactly() -> None:
    first = ticker_fixture()[0]

    assert first.symbol == "COIN01USDT"
    assert first.bid_price == Decimal("100.00")
    assert first.ask_price == Decimal("100.02")
