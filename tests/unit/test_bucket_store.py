from __future__ import annotations

from decimal import Decimal

from app.market.bucket_store import BucketStore, BucketUpdate, SecondBucket, StoreResult


def bucket(open_time_ms: int, *, close: str = "10") -> SecondBucket:
    close_value = Decimal(close)
    return SecondBucket(
        open_time_ms=open_time_ms,
        close_time_ms=open_time_ms + 999,
        open=close_value,
        high=close_value,
        low=close_value,
        close=close_value,
        quote_volume=Decimal("100"),
        trade_count=2,
    )


def update(
    symbol: str, open_time_ms: int, event_time_ms: int, *, close: str = "10"
) -> BucketUpdate:
    return BucketUpdate(symbol, event_time_ms, bucket(open_time_ms, close=close))


def test_rejects_unknown_symbol() -> None:
    store = BucketStore({"BTCUSDT"})
    assert store.add(update("ETHUSDT", 1000, 2000)) is StoreResult.IGNORED_UNKNOWN_SYMBOL


def test_duplicate_does_not_increase_bucket_count() -> None:
    store = BucketStore({"BTCUSDT"})
    assert store.add(update("BTCUSDT", 1000, 2000)) is StoreResult.ADDED
    assert store.add(update("BTCUSDT", 1000, 2000)) is StoreResult.IGNORED_STALE_DUPLICATE
    assert len(store.snapshot("BTCUSDT")) == 1
    assert store.state("BTCUSDT").duplicate_count == 1  # type: ignore[union-attr]


def test_newer_duplicate_replaces_bucket() -> None:
    store = BucketStore({"BTCUSDT"})
    store.add(update("BTCUSDT", 1000, 2000, close="10"))
    assert store.add(update("BTCUSDT", 1000, 2001, close="11")) is StoreResult.UPDATED
    assert store.snapshot("BTCUSDT")[0].close == Decimal("11")


def test_late_event_is_sorted_and_counted() -> None:
    store = BucketStore({"BTCUSDT"})
    store.add(update("BTCUSDT", 2000, 3000))
    store.add(update("BTCUSDT", 1000, 3001))
    assert [item.open_time_ms for item in store.snapshot("BTCUSDT")] == [1000, 2000]
    assert store.state("BTCUSDT").late_event_count == 1  # type: ignore[union-attr]


def test_store_is_bounded_and_version_index_is_trimmed() -> None:
    store = BucketStore({"BTCUSDT"}, max_buckets=3)
    for index in range(10):
        store.add(update("BTCUSDT", index * 1000, index * 1000 + 999))
    state = store.state("BTCUSDT")
    assert state is not None
    assert [item.open_time_ms for item in state.buckets] == [7000, 8000, 9000]
    assert set(state.event_versions) == {7000, 8000, 9000}


def test_replace_symbols_retains_existing_state() -> None:
    store = BucketStore({"BTCUSDT"})
    store.add(update("BTCUSDT", 1000, 2000))
    store.replace_symbols({"BTCUSDT", "ETHUSDT"})
    assert len(store.snapshot("BTCUSDT")) == 1
    assert store.snapshot("ETHUSDT") == ()
