"""Decimal-only volatility metrics over immutable snapshots."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from app.market.windowing import BucketLike, WindowSnapshot

HUNDRED = Decimal("100")


class InvalidMarketDataError(ValueError):
    """Raised when a snapshot contains values that cannot produce valid metrics."""


@dataclass(frozen=True, slots=True)
class WindowMetrics:
    """Metrics required by the later candidate-selection phase."""

    window_start_ms: int
    window_end_ms: int
    open_5m: Decimal
    high_5m: Decimal
    low_5m: Decimal
    close_5m: Decimal
    swing_1m: Decimal | None
    swing_5m: Decimal
    return_5m: Decimal
    range_position: Decimal | None
    quote_volume_5m: Decimal
    trade_count_5m: int
    coverage_ratio: Decimal
    bucket_count: int
    expected_bucket_count: int


def calculate_swing(high: Decimal, low: Decimal) -> Decimal:
    """Calculate ``(high - low) / low * 100`` without float conversion."""
    if low <= 0:
        raise InvalidMarketDataError("low must be positive")
    if high < low:
        raise InvalidMarketDataError("high must not be lower than low")
    return (high - low) / low * HUNDRED


def _validate_bucket(bucket: BucketLike) -> None:
    if bucket.open <= 0:
        raise InvalidMarketDataError("open must be positive")
    if bucket.low <= 0:
        raise InvalidMarketDataError("low must be positive")
    if bucket.high < bucket.low:
        raise InvalidMarketDataError("high must not be lower than low")
    if not bucket.low <= bucket.open <= bucket.high:
        raise InvalidMarketDataError("open must be inside the bucket range")
    if bucket.close <= 0:
        raise InvalidMarketDataError("close must be positive")
    if not bucket.low <= bucket.close <= bucket.high:
        raise InvalidMarketDataError("close must be inside the bucket range")
    if bucket.quote_volume < 0:
        raise InvalidMarketDataError("quote_volume must not be negative")
    if bucket.trade_count < 0:
        raise InvalidMarketDataError("trade_count must not be negative")


def calculate_metrics(
    snapshot: WindowSnapshot,
    *,
    short_window_seconds: int = 60,
) -> WindowMetrics:
    """Calculate short and full-window metrics from a frozen snapshot."""
    if short_window_seconds <= 0:
        raise ValueError("short_window_seconds must be positive")
    if short_window_seconds * 1000 > snapshot.end_ms - snapshot.start_ms:
        raise ValueError("short window must not exceed the full window")
    if not snapshot.buckets:
        raise InvalidMarketDataError("snapshot has no buckets")

    for bucket in snapshot.buckets:
        _validate_bucket(bucket)

    first = snapshot.buckets[0]
    last = snapshot.buckets[-1]
    high_5m = max(bucket.high for bucket in snapshot.buckets)
    low_5m = min(bucket.low for bucket in snapshot.buckets)
    swing_5m = calculate_swing(high_5m, low_5m)
    return_5m = (last.close - first.open) / first.open * HUNDRED

    range_position: Decimal | None
    if high_5m == low_5m:
        range_position = None
    else:
        range_position = (last.close - low_5m) / (high_5m - low_5m) * HUNDRED

    short_start_ms = snapshot.end_ms - short_window_seconds * 1000
    short_buckets = tuple(
        bucket for bucket in snapshot.buckets if bucket.open_time_ms >= short_start_ms
    )
    swing_1m = (
        calculate_swing(
            max(bucket.high for bucket in short_buckets),
            min(bucket.low for bucket in short_buckets),
        )
        if short_buckets
        else None
    )

    expected = snapshot.expected_bucket_count
    if expected <= 0:
        raise InvalidMarketDataError("snapshot expects no buckets")
    if snapshot.bucket_count > expected:
        raise InvalidMarketDataError("snapshot contains more buckets than expected")
    coverage = Decimal(snapshot.bucket_count) / Decimal(expected)

    return WindowMetrics(
        window_start_ms=snapshot.start_ms,
        window_end_ms=snapshot.end_ms,
        open_5m=first.open,
        high_5m=high_5m,
        low_5m=low_5m,
        close_5m=last.close,
        swing_1m=swing_1m,
        swing_5m=swing_5m,
        return_5m=return_5m,
        range_position=range_position,
        quote_volume_5m=sum(
            (bucket.quote_volume for bucket in snapshot.buckets), start=Decimal("0")
        ),
        trade_count_5m=sum(bucket.trade_count for bucket in snapshot.buckets),
        coverage_ratio=coverage,
        bucket_count=snapshot.bucket_count,
        expected_bucket_count=expected,
    )
