"""Small async client for Binance public REST market-data endpoints."""

from __future__ import annotations

import asyncio
import json
from collections.abc import Awaitable, Callable, Mapping, Sequence
from typing import Any

import aiohttp

from app.exceptions import (
    BinanceIpBanError,
    BinancePayloadError,
    BinanceRateLimitError,
    BinanceRestError,
    BinanceUnavailableError,
)
from app.models import BookTicker

Sleep = Callable[[float], Awaitable[None]]


class BinanceRestClient:
    """Call unauthenticated Binance endpoints with bounded, observable retries."""

    def __init__(
        self,
        base_url: str,
        *,
        session: aiohttp.ClientSession | None = None,
        timeout_seconds: float = 10.0,
        max_attempts: int = 3,
        sleep: Sleep = asyncio.sleep,
    ) -> None:
        if max_attempts < 1:
            raise ValueError("max_attempts must be at least 1")
        self._base_url = base_url.rstrip("/")
        self._session = session
        self._owns_session = session is None
        self._timeout = aiohttp.ClientTimeout(total=timeout_seconds)
        self._max_attempts = max_attempts
        self._sleep = sleep
        self.last_weight_headers: dict[str, str] = {}

    async def __aenter__(self) -> BinanceRestClient:
        await self._ensure_session()
        return self

    async def __aexit__(self, *_args: object) -> None:
        await self.close()

    async def close(self) -> None:
        if self._owns_session and self._session is not None and not self._session.closed:
            await self._session.close()

    async def ping(self) -> None:
        payload = await self._get("/api/v3/ping")
        if not isinstance(payload, dict):
            raise BinancePayloadError("ping response must be an object")

    async def server_time(self) -> int:
        payload = await self._get("/api/v3/time")
        if not isinstance(payload, dict) or not isinstance(payload.get("serverTime"), int):
            raise BinancePayloadError("time response missing integer serverTime")
        server_time = payload["serverTime"]
        assert isinstance(server_time, int)
        return server_time

    async def exchange_info(self) -> Mapping[str, Any]:
        payload = await self._get("/api/v3/exchangeInfo")
        if not isinstance(payload, dict) or not isinstance(payload.get("symbols"), list):
            raise BinancePayloadError("exchangeInfo response missing symbols array")
        return payload

    async def ticker_24hr(self) -> Sequence[Mapping[str, Any]]:
        payload = await self._get("/api/v3/ticker/24hr")
        if not isinstance(payload, list) or not all(isinstance(item, dict) for item in payload):
            raise BinancePayloadError("24hr ticker response must be an array of objects")
        return payload

    async def book_ticker(self, symbols: Sequence[str]) -> tuple[BookTicker, ...]:
        """Fetch best bid/ask for a non-empty preliminary symbol list."""
        normalized = tuple(dict.fromkeys(symbol.upper() for symbol in symbols if symbol))
        if not normalized:
            raise ValueError("symbols must not be empty")
        payload = await self._get(
            "/api/v3/ticker/bookTicker",
            params={"symbols": json.dumps(normalized, separators=(",", ":"))},
        )
        if not isinstance(payload, list):
            raise BinancePayloadError("bookTicker response must be an array")
        return tuple(BookTicker.from_payload(item) for item in payload)

    async def _ensure_session(self) -> aiohttp.ClientSession:
        if self._session is None:
            self._session = aiohttp.ClientSession(timeout=self._timeout)
        return self._session

    async def _get(self, path: str, *, params: Mapping[str, str] | None = None) -> Any:
        session = await self._ensure_session()
        last_error: BaseException | None = None
        for attempt in range(1, self._max_attempts + 1):
            try:
                async with session.get(
                    f"{self._base_url}{path}", params=params, timeout=self._timeout
                ) as response:
                    self._capture_weight_headers(response.headers)
                    if response.status == 418:
                        retry_after = _retry_after_seconds(response.headers)
                        raise BinanceIpBanError(
                            f"Binance IP ban is active; retry after {retry_after:g} seconds"
                        )
                    if response.status == 429:
                        retry_after = _retry_after_seconds(response.headers)
                        if attempt == self._max_attempts:
                            raise BinanceRateLimitError(
                                "Binance rate limit remained active after bounded retries"
                            )
                        await self._sleep(retry_after)
                        continue
                    if response.status >= 500:
                        body = await response.text()
                        last_error = BinanceUnavailableError(
                            f"Binance returned HTTP {response.status}: {_safe_body(body)}"
                        )
                        if attempt == self._max_attempts:
                            raise last_error
                        await self._sleep(float(2 ** (attempt - 1)))
                        continue
                    if response.status >= 400:
                        body = await response.text()
                        raise BinanceRestError(
                            f"Binance returned HTTP {response.status}: {_safe_body(body)}"
                        )
                    try:
                        return await response.json(content_type=None)
                    except (ValueError, aiohttp.ContentTypeError) as error:
                        raise BinancePayloadError("Binance returned invalid JSON") from error
            except BinanceIpBanError:
                raise
            except (TimeoutError, aiohttp.ClientConnectionError) as error:
                last_error = error
                if attempt == self._max_attempts:
                    raise BinanceUnavailableError(
                        "Binance request failed after bounded retries"
                    ) from error
                await self._sleep(float(2 ** (attempt - 1)))
        raise BinanceUnavailableError("Binance request failed") from last_error

    def _capture_weight_headers(self, headers: Mapping[str, str]) -> None:
        self.last_weight_headers = {
            key: value
            for key, value in headers.items()
            if key.upper().startswith("X-MBX-USED-WEIGHT")
        }


def _retry_after_seconds(headers: Mapping[str, str]) -> float:
    raw = headers.get("Retry-After", "1")
    try:
        return max(0.0, float(raw))
    except ValueError:
        return 1.0


def _safe_body(body: str) -> str:
    compact = " ".join(body.split())
    return compact[:200] if compact else "empty response"
