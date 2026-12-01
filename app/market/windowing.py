"""Deterministic event-time window snapshots."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import Protocol


class BucketLike(Protocol):
    """Structural interface accepted from the market-stream phase."""

    open_time_ms: int
    close_time_ms: int
    open: Decimal
    high: Decimal
    low: Decimal
    close: Decimal
    quote_volume: Decimal
    trade_count: int


@dataclass(frozen=True, slots=True)
class WindowSnapshot:
    """Immutable, event-time ordered input for metric calculation."""

    start_ms: int
    end_ms: int
    bucket_seconds: int
    buckets: tuple[BucketLike, ...]

    @property
    def expected_bucket_count(self) -> int:
        return (self.end_ms - self.start_ms) // (self.bucket_seconds * 1000)

    @property
    def bucket_count(self) -> int:
        return len(self.buckets)


def aligned_window(now_ms: int, window_seconds: int) -> tuple[int, int]:
    """Return the latest completed epoch-aligned ``[start, end)`` window."""
    if now_ms < 0:
        raise ValueError("now_ms must not be negative")
    if window_seconds <= 0:
        raise ValueError("window_seconds must be positive")
    width_ms = window_seconds * 1000
    end_ms = (now_ms // width_ms) * width_ms
    return end_ms - width_ms, end_ms


def snapshot_window[BucketT: BucketLike](
    buckets: list[BucketT] | tuple[BucketT, ...],
    *,
    start_ms: int,
    end_ms: int,
    bucket_seconds: int = 1,
) -> WindowSnapshot:
    """Freeze buckets in ``[start_ms, end_ms)`` and deduplicate by event time.

    If multiple versions of a closed bucket are present, the last version from
    the input wins. The returned tuple cannot be changed by later store updates.
    """
    if start_ms < 0:
        raise ValueError("start_ms must not be negative")
    if end_ms <= start_ms:
        raise ValueError("end_ms must be greater than start_ms")
    if bucket_seconds <= 0:
        raise ValueError("bucket_seconds must be positive")
    duration_ms = end_ms - start_ms
    bucket_width_ms = bucket_seconds * 1000
    if duration_ms % bucket_width_ms != 0:
        raise ValueError("window duration must be divisible by bucket width")

    unique: dict[int, BucketLike] = {}
    for bucket in buckets:
        if start_ms <= bucket.open_time_ms < end_ms:
            unique[bucket.open_time_ms] = bucket

    ordered = tuple(unique[key] for key in sorted(unique))
    return WindowSnapshot(
        start_ms=start_ms,
        end_ms=end_ms,
        bucket_seconds=bucket_seconds,
        buckets=ordered,
    )
