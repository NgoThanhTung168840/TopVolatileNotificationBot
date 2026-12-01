from __future__ import annotations

from dataclasses import dataclass, replace
from decimal import Decimal

import pytest

from app.market.metrics import InvalidMarketDataError, calculate_metrics, calculate_swing
from app.market.windowing import snapshot_window


@dataclass(frozen=True)
class Bucket:
    open_time_ms: int
    close_time_ms: int
    open: Decimal
    high: Decimal
    low: Decimal
    close: Decimal
    quote_volume: Decimal = Decimal("1")
    trade_count: int = 1


def bucket(second: int, price: str = "100", **changes: object) -> Bucket:
    value = Decimal(price)
    base = Bucket(
        open_time_ms=second * 1000,
        close_time_ms=second * 1000 + 999,
        open=value,
        high=value,
        low=value,
        close=value,
    )
    return replace(base, **changes)


def metrics_for(buckets: list[Bucket]):
    snapshot = snapshot_window(buckets, start_ms=0, end_ms=300_000)
    return calculate_metrics(snapshot)


def test_swing_formula_is_ten_percent() -> None:
    assert calculate_swing(Decimal("110"), Decimal("100")) == Decimal("10.0")


def test_swing_is_independent_from_net_return() -> None:
    result = metrics_for(
        [
            bucket(0, open=Decimal("100"), high=Decimal("100"), low=Decimal("100")),
            bucket(1, high=Decimal("110"), low=Decimal("90"), close=Decimal("100.1")),
        ]
    )
    assert result.swing_5m == (Decimal("20") / Decimal("90")) * Decimal("100")
    assert result.return_5m == Decimal("0.1")


@pytest.mark.parametrize(
    "count,expected", [(300, "1"), (240, "0.8"), (239, str(Decimal(239) / Decimal(300)))]
)
def test_coverage_uses_unique_bucket_count(count: int, expected: str) -> None:
    result = metrics_for([bucket(second) for second in range(count)])
    assert result.coverage_ratio == Decimal(expected)


def test_range_position_is_none_for_flat_window() -> None:
    assert metrics_for([bucket(0), bucket(1)]).range_position is None


def test_short_swing_only_uses_last_sixty_seconds() -> None:
    buckets = [bucket(0, high=Decimal("200"), low=Decimal("50"))]
    buckets.extend(bucket(second) for second in range(240, 300))
    result = metrics_for(buckets)
    assert result.swing_5m == Decimal("300")
    assert result.swing_1m == Decimal("0")


def test_volume_and_trade_count_are_summed() -> None:
    result = metrics_for(
        [
            bucket(0, quote_volume=Decimal("1.25"), trade_count=2),
            bucket(1, quote_volume=Decimal("2.75"), trade_count=3),
        ]
    )
    assert result.quote_volume_5m == Decimal("4.00")
    assert result.trade_count_5m == 5


def test_snapshot_does_not_change_after_late_event() -> None:
    buckets = [bucket(0)]
    snapshot = snapshot_window(buckets, start_ms=0, end_ms=300_000)
    buckets.append(bucket(1, high=Decimal("120")))
    assert calculate_metrics(snapshot).swing_5m == Decimal("0")


def test_late_event_present_before_snapshot_is_included() -> None:
    result = metrics_for([bucket(2), bucket(1, high=Decimal("120"))])
    assert result.swing_5m == Decimal("20.0")


@pytest.mark.parametrize(
    "changes",
    [
        {"open": Decimal("0")},
        {"low": Decimal("0")},
        {"low": Decimal("101"), "high": Decimal("100")},
        {"open": Decimal("102"), "high": Decimal("101")},
        {"close": Decimal("0")},
        {"close": Decimal("98"), "low": Decimal("99")},
        {"quote_volume": Decimal("-1")},
        {"trade_count": -1},
    ],
)
def test_invalid_market_values_are_rejected(changes: dict[str, object]) -> None:
    with pytest.raises(InvalidMarketDataError):
        metrics_for([bucket(0, **changes)])


def test_empty_snapshot_is_rejected() -> None:
    with pytest.raises(InvalidMarketDataError):
        metrics_for([])


@pytest.mark.parametrize("seconds", [0, -1, 301])
def test_invalid_short_window_is_rejected(seconds: int) -> None:
    snapshot = snapshot_window([bucket(0)], start_ms=0, end_ms=300_000)
    with pytest.raises(ValueError):
        calculate_metrics(snapshot, short_window_seconds=seconds)


def test_decimal_precision_is_preserved() -> None:
    result = metrics_for(
        [
            bucket(0, price="0.00000001"),
            bucket(1, price="0.00000001", high=Decimal("0.00000002")),
        ]
    )
    assert result.swing_5m == Decimal("100")


def test_swing_monotonicity_for_higher_highs_and_lower_lows() -> None:
    baseline = calculate_swing(Decimal("110"), Decimal("100"))
    for higher_high in (Decimal("111"), Decimal("120"), Decimal("1000")):
        assert calculate_swing(higher_high, Decimal("100")) >= baseline
    for lower_low in (Decimal("99"), Decimal("90"), Decimal("1")):
        assert calculate_swing(Decimal("110"), lower_low) >= baseline


def test_range_position_stays_within_percentage_range() -> None:
    result = metrics_for(
        [
            bucket(0, high=Decimal("110"), low=Decimal("90"), close=Decimal("95")),
            bucket(1, high=Decimal("110"), low=Decimal("90"), close=Decimal("105")),
        ]
    )
    assert result.range_position is not None
    assert Decimal("0") <= result.range_position <= Decimal("100")


def test_coverage_cannot_exceed_one() -> None:
    buckets = [bucket(0)]
    buckets.extend(
        replace(bucket(0), open_time_ms=millisecond, close_time_ms=millisecond)
        for millisecond in range(1, 301)
    )
    with pytest.raises(InvalidMarketDataError, match="more buckets"):
        metrics_for(buckets)
