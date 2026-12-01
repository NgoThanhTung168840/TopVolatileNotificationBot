"""Bounded, in-memory storage for closed one-second candles."""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
from decimal import Decimal
from enum import StrEnum


@dataclass(slots=True, frozen=True)
class SecondBucket:
    """A finalized Binance one-second kline."""

    open_time_ms: int
    close_time_ms: int
    open: Decimal
    high: Decimal
    low: Decimal
    close: Decimal
    quote_volume: Decimal
    trade_count: int


@dataclass(slots=True, frozen=True)
class BucketUpdate:
    """A bucket plus the Binance event timestamp used for idempotent replacement."""

    symbol: str
    event_time_ms: int
    bucket: SecondBucket


class StoreResult(StrEnum):
    """Outcome of an attempted bucket insertion."""

    ADDED = "added"
    UPDATED = "updated"
    IGNORED_UNKNOWN_SYMBOL = "ignored_unknown_symbol"
    IGNORED_STALE_DUPLICATE = "ignored_stale_duplicate"


@dataclass(slots=True)
class SymbolState:
    """Bounded state for one subscribed symbol."""

    symbol: str
    max_buckets: int
    buckets: deque[SecondBucket] = field(init=False)
    event_versions: dict[int, int] = field(default_factory=dict)
    last_event_time_ms: int | None = None
    last_closed_bucket_ms: int | None = None
    duplicate_count: int = 0
    late_event_count: int = 0

    def __post_init__(self) -> None:
        self.buckets = deque(maxlen=self.max_buckets)


class BucketStore:
    """Store finalized buckets without allowing unbounded memory growth."""

    def __init__(self, symbols: set[str] | tuple[str, ...], max_buckets: int = 320) -> None:
        if max_buckets <= 0:
            raise ValueError("max_buckets must be positive")
        normalized = {symbol.strip().upper() for symbol in symbols if symbol.strip()}
        self._max_buckets = max_buckets
        self._states = {
            symbol: SymbolState(symbol=symbol, max_buckets=max_buckets)
            for symbol in sorted(normalized)
        }

    @property
    def symbols(self) -> tuple[str, ...]:
        return tuple(self._states)

    def replace_symbols(self, symbols: set[str] | tuple[str, ...]) -> None:
        """Update the catalog while retaining state for symbols that remain active."""
        normalized = {symbol.strip().upper() for symbol in symbols if symbol.strip()}
        self._states = {
            symbol: self._states.get(
                symbol, SymbolState(symbol=symbol, max_buckets=self._max_buckets)
            )
            for symbol in sorted(normalized)
        }

    def add(self, update: BucketUpdate) -> StoreResult:
        symbol = update.symbol.upper()
        state = self._states.get(symbol)
        if state is None:
            return StoreResult.IGNORED_UNKNOWN_SYMBOL

        bucket = update.bucket
        existing_version = state.event_versions.get(bucket.open_time_ms)
        if existing_version is not None:
            state.duplicate_count += 1
            if update.event_time_ms <= existing_version:
                return StoreResult.IGNORED_STALE_DUPLICATE
            self._replace_bucket(state, bucket)
            result = StoreResult.UPDATED
        else:
            if (
                state.last_closed_bucket_ms is not None
                and bucket.open_time_ms < state.last_closed_bucket_ms
            ):
                state.late_event_count += 1
            self._append_bucket(state, bucket)
            result = StoreResult.ADDED

        state.event_versions[bucket.open_time_ms] = update.event_time_ms
        state.last_event_time_ms = max(state.last_event_time_ms or 0, update.event_time_ms)
        state.last_closed_bucket_ms = max(state.last_closed_bucket_ms or 0, bucket.open_time_ms)
        self._trim_versions(state)
        return result

    def snapshot(self, symbol: str) -> tuple[SecondBucket, ...]:
        state = self._states.get(symbol.upper())
        if state is None:
            return ()
        return tuple(state.buckets)

    def state(self, symbol: str) -> SymbolState | None:
        return self._states.get(symbol.upper())

    @staticmethod
    def _replace_bucket(state: SymbolState, replacement: SecondBucket) -> None:
        ordered = [
            replacement if item.open_time_ms == replacement.open_time_ms else item
            for item in state.buckets
        ]
        ordered.sort(key=lambda item: item.open_time_ms)
        state.buckets = deque(ordered, maxlen=state.max_buckets)

    @staticmethod
    def _append_bucket(state: SymbolState, bucket: SecondBucket) -> None:
        ordered = [*state.buckets, bucket]
        ordered.sort(key=lambda item: item.open_time_ms)
        state.buckets = deque(ordered[-state.max_buckets :], maxlen=state.max_buckets)

    @staticmethod
    def _trim_versions(state: SymbolState) -> None:
        retained = {bucket.open_time_ms for bucket in state.buckets}
        stale_keys = set(state.event_versions) - retained
        for key in stale_keys:
            del state.event_versions[key]
