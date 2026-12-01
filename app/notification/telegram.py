"""Bounded-retry Telegram Bot API client with in-process idempotency."""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable, Mapping
from dataclasses import dataclass
from typing import Any, Protocol

import aiohttp

from app.exceptions import TelegramError

Sleep = Callable[[float], Awaitable[None]]


class TelegramHealth(Protocol):
    def mark_telegram_failure(self) -> None: ...


@dataclass(frozen=True, slots=True)
class SentMessage:
    message_id: int
    chat_id: int


class TelegramClient:
    """Call getMe/sendMessage without including the token in raised errors."""

    def __init__(
        self,
        token: str,
        chat_id: int,
        *,
        session: aiohttp.ClientSession | None = None,
        max_attempts: int = 3,
        retry_delays: tuple[float, ...] = (2.0, 5.0),
        sleep: Sleep = asyncio.sleep,
        health: TelegramHealth | None = None,
    ) -> None:
        if not token:
            raise ValueError("token must not be empty")
        if max_attempts < 1:
            raise ValueError("max_attempts must be at least 1")
        if max_attempts > 1 and not retry_delays:
            raise ValueError("retry_delays must not be empty when retries are enabled")
        self._base_url = f"https://api.telegram.org/bot{token}"
        self._chat_id = chat_id
        self._session = session
        self._owns_session = session is None
        self._max_attempts = max_attempts
        self._retry_delays = retry_delays
        self._sleep = sleep
        self._health = health
        self._sent_windows: set[int] = set()
        self._locks: dict[int, asyncio.Lock] = {}

    async def close(self) -> None:
        if self._owns_session and self._session is not None and not self._session.closed:
            await self._session.close()

    async def get_me(self) -> Mapping[str, Any]:
        payload = await self._request("getMe", {})
        result = payload.get("result")
        if not isinstance(result, dict):
            raise TelegramError("Telegram getMe response is missing result")
        return result

    async def send_report(self, window_end_ms: int, text: str) -> SentMessage | None:
        """Send a window once while this client state remains in memory."""
        lock = self._locks.setdefault(window_end_ms, asyncio.Lock())
        async with lock:
            if window_end_ms in self._sent_windows:
                return None
            payload = await self._request(
                "sendMessage",
                {"chat_id": self._chat_id, "text": text, "parse_mode": "HTML"},
            )
            # Telegram already accepted the message. Mark it before local parsing
            # so a malformed success response cannot cause a duplicate send.
            self._sent_windows.add(window_end_ms)
            self._locks.pop(window_end_ms, None)
            return parse_sent_message(payload)

    async def _session_or_create(self) -> aiohttp.ClientSession:
        if self._session is None:
            self._session = aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=10))
        return self._session

    async def _request(self, method: str, data: Mapping[str, Any]) -> Mapping[str, Any]:
        session = await self._session_or_create()
        last_error: BaseException | None = None
        for attempt in range(self._max_attempts):
            try:
                async with session.post(f"{self._base_url}/{method}", json=data) as response:
                    payload = await response.json(content_type=None)
                    if response.status == 429:
                        await self._retry(attempt, _telegram_retry_after(payload))
                        continue
                    if response.status >= 500:
                        last_error = TelegramError("Telegram is temporarily unavailable")
                        await self._retry(attempt, None)
                        continue
                    if response.status >= 400 or not isinstance(payload, dict):
                        raise TelegramError("Telegram rejected the request")
                    if payload.get("ok") is not True:
                        raise TelegramError("Telegram returned ok=false")
                    return payload
            except (TimeoutError, aiohttp.ClientConnectionError) as error:
                last_error = error
                await self._retry(attempt, None)
                continue
        if self._health is not None:
            self._health.mark_telegram_failure()
        raise TelegramError("Telegram request failed after bounded retries") from last_error

    async def _retry(self, attempt: int, retry_after: float | None) -> None:
        if attempt + 1 >= self._max_attempts:
            return
        delay = retry_after
        if delay is None:
            delay = self._retry_delays[min(attempt, len(self._retry_delays) - 1)]
        await self._sleep(max(0.0, delay))


def parse_sent_message(payload: Mapping[str, Any]) -> SentMessage:
    if payload.get("ok") is not True:
        raise TelegramError("Telegram sendMessage returned ok=false")
    result = payload.get("result")
    if not isinstance(result, dict) or not isinstance(result.get("message_id"), int):
        raise TelegramError("Telegram sendMessage response is missing message_id")
    chat = result.get("chat")
    if not isinstance(chat, dict) or not isinstance(chat.get("id"), int):
        raise TelegramError("Telegram sendMessage response is missing chat id")
    return SentMessage(message_id=result["message_id"], chat_id=chat["id"])


def _telegram_retry_after(payload: object) -> float:
    if not isinstance(payload, dict):
        return 1.0
    parameters = payload.get("parameters")
    if not isinstance(parameters, dict):
        return 1.0
    value = parameters.get("retry_after", 1)
    return float(value) if isinstance(value, (int, float)) else 1.0
