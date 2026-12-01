from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

import pytest

from app.market.windowing import aligned_window, snapshot_window


@dataclass(frozen=True)
class Bucket:
    open_time_ms: int
    close_time_ms: int
    open: Decimal = Decimal("100")
    high: Decimal = Decimal("101")
    low: Decimal = Decimal("99")
    close: Decimal = Decimal("100")
    quote_volume: Decimal = Decimal("1")
    trade_count: int = 1


def test_aligned_window_returns_latest_completed_epoch_window() -> None:
    assert aligned_window(617_000, 300) == (300_000, 600_000)


@pytest.mark.parametrize("now_ms,window_seconds", [(-1, 300), (1, 0), (1, -1)])
def test_aligned_window_rejects_invalid_input(now_ms: int, window_seconds: int) -> None:
    with pytest.raises(ValueError):
        aligned_window(now_ms, window_seconds)


def test_snapshot_uses_half_open_interval() -> None:
    buckets = [
        Bucket(299_000, 299_999),
        Bucket(300_000, 300_999),
        Bucket(599_000, 599_999),
        Bucket(600_000, 600_999),
    ]
    snapshot = snapshot_window(buckets, start_ms=300_000, end_ms=600_000)
    assert [bucket.open_time_ms for bucket in snapshot.buckets] == [300_000, 599_000]


def test_snapshot_deduplicates_last_version_and_orders_by_event_time() -> None:
    old = Bucket(301_000, 301_999, close=Decimal("100"))
    new = Bucket(301_000, 301_999, close=Decimal("105"))
    snapshot = snapshot_window(
        [Bucket(302_000, 302_999), old, new], start_ms=300_000, end_ms=600_000
    )
    assert [bucket.open_time_ms for bucket in snapshot.buckets] == [301_000, 302_000]
    assert snapshot.buckets[0].close == Decimal("105")


def test_snapshot_is_immutable_from_later_input_changes() -> None:
    buckets = [Bucket(300_000, 300_999)]
    snapshot = snapshot_window(buckets, start_ms=300_000, end_ms=600_000)
    buckets.append(Bucket(301_000, 301_999))
    assert snapshot.bucket_count == 1


def test_expected_count_uses_bucket_width() -> None:
    snapshot = snapshot_window([], start_ms=0, end_ms=300_000, bucket_seconds=1)
    assert snapshot.expected_bucket_count == 300


@pytest.mark.parametrize(
    "kwargs",
    [
        {"start_ms": -1, "end_ms": 1},
        {"start_ms": 1, "end_ms": 1},
        {"start_ms": 0, "end_ms": 1_000, "bucket_seconds": 0},
        {"start_ms": 0, "end_ms": 1_500, "bucket_seconds": 1},
    ],
)
def test_snapshot_rejects_invalid_window(kwargs: dict[str, int]) -> None:
    with pytest.raises(ValueError):
        snapshot_window([], **kwargs)
