from dataclasses import replace
from decimal import Decimal
from typing import cast

from app.market.metrics import WindowMetrics
from app.market.selector import (
    BookTickerClient,
    CandidateInput,
    CandidateSelector,
    calculate_spread,
)
from app.models import BookTicker

D = Decimal


def metrics(
    *,
    swing: str = "5",
    volume: str = "1000",
    trades: int = 10,
    coverage: str = "1",
    low: str = "100",
) -> WindowMetrics:
    low_value = D(low)
    return WindowMetrics(
        window_start_ms=0,
        window_end_ms=300_000,
        open_5m=low_value,
        high_5m=low_value * (D("1") + D(swing) / D("100")),
        low_5m=low_value,
        close_5m=low_value,
        swing_1m=None,
        swing_5m=D(swing),
        return_5m=D("0"),
        range_position=None,
        quote_volume_5m=D(volume),
        trade_count_5m=trades,
        coverage_ratio=D(coverage),
        bucket_count=300,
        expected_bucket_count=300,
    )


def item(symbol: str, **metric_values: object) -> CandidateInput:
    return CandidateInput(
        symbol=symbol,
        metrics=metrics(**metric_values),  # type: ignore[arg-type]
        quote_volume_24h=D("10000000"),
    )


def selector(**overrides: object) -> CandidateSelector:
    values: dict[str, object] = {
        "minimum_coverage_ratio": D("0.8"),
        "minimum_quote_volume_24h": D("5000000"),
        "minimum_quote_volume_5m": D("100"),
        "minimum_trade_count_5m": 5,
        "maximum_spread_percent": D("0.05"),
        "preliminary_top_n": 20,
        "top_n": 5,
    }
    values.update(overrides)
    return CandidateSelector(cast(BookTickerClient, object()), **values)  # type: ignore[arg-type]


def quote(symbol: str, bid: str = "100", ask: str = "100.02") -> BookTicker:
    return BookTicker(symbol, D(bid), D(ask))


def test_mandatory_filters_remove_low_coverage_volume_and_trade_count() -> None:
    low_coverage = item("COVERAGE", coverage="0.79")
    low_volume_24h = replace(item("DAYVOLUME"), quote_volume_24h=D("4999999"))
    low_trades = item("TRADES", trades=4)
    valid = item("VALID")

    result = selector().preliminary([low_coverage, low_volume_24h, low_trades, valid])

    assert [candidate.symbol for candidate in result] == ["VALID"]


def test_zero_low_and_non_finite_swing_are_removed() -> None:
    zero_low = item("ZERO", low="0")
    infinite = replace(item("INFINITE"), metrics=replace(metrics(), swing_5m=D("Infinity")))

    assert selector().preliminary([zero_low, infinite]) == ()


def test_spread_zero_when_ask_equals_bid() -> None:
    assert calculate_spread(quote("SAME", "10", "10")) == D("0")


def test_invalid_book_quotes_are_rejected() -> None:
    assert calculate_spread(quote("CROSSED", "10", "9")) is None
    assert calculate_spread(quote("ZEROBID", "0", "9")) is None
    assert calculate_spread(quote("ZEROASK", "9", "0")) is None


def test_spread_at_threshold_is_kept_and_above_is_removed() -> None:
    candidate = item("EDGE")
    at_threshold = quote("EDGE", "99.975", "100.025")
    threshold = calculate_spread(at_threshold)
    assert threshold == D("0.05")

    selected = selector(maximum_spread_percent=D("0.05")).finalize([candidate], [at_threshold])
    removed = selector(maximum_spread_percent=D("0.049")).finalize([candidate], [at_threshold])

    assert [entry.symbol for entry in selected] == ["EDGE"]
    assert removed == ()


def test_preliminary_tie_breaks_by_volume_trades_then_symbol() -> None:
    inputs = [
        item("B", volume="200", trades=10),
        item("A", volume="200", trades=10),
        item("C", volume="100", trades=50),
        item("D", volume="200", trades=20),
    ]

    assert [value.symbol for value in selector().preliminary(inputs)] == ["D", "A", "B", "C"]


def test_final_tie_breaks_by_volume_spread_trades_coverage_and_symbol() -> None:
    inputs = [
        item("SYMBOLB", volume="200", trades=20, coverage="0.9"),
        item("SYMBOLA", volume="200", trades=20, coverage="0.9"),
        item("COVERAGE", volume="200", trades=20, coverage="1"),
        item("TRADES", volume="200", trades=30, coverage="0.8"),
        item("SPREAD", volume="200", trades=10, coverage="0.8"),
        item("VOLUME", volume="300", trades=5, coverage="0.8"),
    ]
    quotes = [
        quote("SYMBOLB", ask="100.02"),
        quote("SYMBOLA", ask="100.02"),
        quote("COVERAGE", ask="100.02"),
        quote("TRADES", ask="100.02"),
        quote("SPREAD", ask="100.01"),
        quote("VOLUME", ask="100.03"),
    ]

    result = selector(top_n=10).finalize(inputs, quotes)

    assert [entry.symbol for entry in result] == [
        "VOLUME",
        "SPREAD",
        "TRADES",
        "COVERAGE",
        "SYMBOLA",
        "SYMBOLB",
    ]


def test_fewer_than_five_valid_symbols_returns_actual_count() -> None:
    result = selector().finalize([item("ONLY")], [quote("ONLY")])

    assert len(result) == 1
    assert result[0].rank == 1
