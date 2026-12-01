"""Combined Binance WebSocket client and bounded ingestion pipeline."""

from __future__ import annotations

import asyncio
import random
from collections.abc import Iterable
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any

import aiohttp

from app.binance.parser import parse_kline_message
from app.exceptions import MarketDataError
from app.health import IngestionHealth
from app.market.bucket_store import BucketStore, BucketUpdate


def split_symbols(symbols: Iterable[str], max_streams: int) -> tuple[tuple[str, ...], ...]:
    """Normalize, de-duplicate, and split symbols without subscription overlap."""
    if max_streams <= 0:
        raise ValueError("max_streams must be positive")
    normalized = sorted({symbol.strip().upper() for symbol in symbols if symbol.strip()})
    return tuple(
        tuple(normalized[index : index + max_streams])
        for index in range(0, len(normalized), max_streams)
    )


def subscription_payload(symbols: Iterable[str], request_id: str | int) -> dict[str, Any]:
    """Build one Binance SUBSCRIBE control message."""
    streams = [f"{symbol.strip().lower()}@kline_1s" for symbol in symbols if symbol.strip()]
    if not streams:
        raise ValueError("at least one symbol is required")
    return {"method": "SUBSCRIBE", "params": streams, "id": request_id}


@dataclass(slots=True)
class BoundedUpdateQueue:
    """Queue wrapper that records overflow instead of silently losing reliability."""

    max_size: int
    health: IngestionHealth
    queue: asyncio.Queue[BucketUpdate] = field(init=False)

    def __post_init__(self) -> None:
        if self.max_size <= 0:
            raise ValueError("max_size must be positive")
        self.queue = asyncio.Queue(maxsize=self.max_size)

    def try_put(self, update: BucketUpdate) -> bool:
        try:
            self.queue.put_nowait(update)
        except asyncio.QueueFull:
            self.health.mark_queue_overflow()
            return False
        return True

    async def get(self) -> BucketUpdate:
        return await self.queue.get()

    def task_done(self) -> None:
        self.queue.task_done()


class MarketDataPipeline:
    """Parse messages into a bounded queue and store them through one consumer."""

    def __init__(
        self,
        store: BucketStore,
        *,
        queue_size: int,
        health: IngestionHealth | None = None,
    ) -> None:
        self.store = store
        self.health = health or IngestionHealth()
        self.updates = BoundedUpdateQueue(queue_size, self.health)

    def ingest(self, message: str | bytes | dict[str, Any]) -> bool:
        try:
            update = parse_kline_message(message)
        except MarketDataError:
            self.health.mark_parse_error()
            return False
        if update is None:
            return True
        return self.updates.try_put(update)

    async def process_one(self) -> None:
        update = await self.updates.get()
        try:
            self.store.add(update)
        finally:
            self.updates.task_done()

    def process_available(self, limit: int | None = None) -> int:
        """Drain queued updates without blocking, mainly for controlled batch work."""
        processed = 0
        while limit is None or processed < limit:
            try:
                update = self.updates.queue.get_nowait()
            except asyncio.QueueEmpty:
                break
            try:
                self.store.add(update)
            finally:
                self.updates.task_done()
            processed += 1
        return processed

    async def run_consumer(self, stop: asyncio.Event) -> None:
        while not stop.is_set():
            try:
                await asyncio.wait_for(self.process_one(), timeout=0.1)
            except TimeoutError:
                continue


class BinanceWebSocketClient:
    """Reconnect-capable client for a single combined stream connection."""

    def __init__(
        self,
        session: aiohttp.ClientSession,
        base_url: str,
        symbols: tuple[str, ...],
        pipeline: MarketDataPipeline,
        *,
        reconnect_base_seconds: Decimal = Decimal("1"),
        reconnect_max_seconds: Decimal = Decimal("60"),
    ) -> None:
        if not symbols:
            raise ValueError("symbols must not be empty")
        self._session = session
        self._url = f"{base_url.rstrip('/')}/stream"
        self._symbols = symbols
        self._pipeline = pipeline
        self._base_delay = float(reconnect_base_seconds)
        self._max_delay = float(reconnect_max_seconds)

    async def consume_once(self, stop: asyncio.Event) -> None:
        async with self._session.ws_connect(self._url, autoping=True, heartbeat=None) as socket:
            await socket.send_json(subscription_payload(self._symbols, "kline-subscribe"))
            async for message in socket:
                if stop.is_set():
                    break
                if message.type in {
                    aiohttp.WSMsgType.TEXT,
                    aiohttp.WSMsgType.BINARY,
                }:
                    self._pipeline.ingest(message.data)
                elif message.type in {
                    aiohttp.WSMsgType.CLOSE,
                    aiohttp.WSMsgType.CLOSED,
                    aiohttp.WSMsgType.ERROR,
                }:
                    break

    async def run_forever(self, stop: asyncio.Event) -> None:
        attempt = 0
        while not stop.is_set():
            try:
                await self.consume_once(stop)
                if stop.is_set():
                    return
            except (aiohttp.ClientError, TimeoutError, OSError):
                pass
            self._pipeline.health.mark_disconnect()
            cap = min(self._max_delay, self._base_delay * (2**attempt))
            attempt = min(attempt + 1, 30)
            try:
                await asyncio.wait_for(stop.wait(), timeout=random.uniform(0, cap))
            except TimeoutError:
                continue
