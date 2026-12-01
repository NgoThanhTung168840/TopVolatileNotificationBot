from __future__ import annotations

import json
from collections.abc import Mapping
from pathlib import Path
from typing import Any

import aiohttp
import pytest

from app.exceptions import TelegramError
from app.health import IngestionHealth
from app.notification.telegram import TelegramClient, parse_sent_message

FIXTURES = Path(__file__).parents[1] / "fixtures"


class FakeResponse:
    def __init__(self, status: int, payload: object) -> None:
        self.status = status
        self._payload = payload

    async def __aenter__(self) -> FakeResponse:
        return self

    async def __aexit__(self, *_args: object) -> None:
        return None

    async def json(self, *, content_type: object = None) -> object:
        return self._payload


class FakeSession:
    closed = False

    def __init__(self, outcomes: list[FakeResponse | BaseException]) -> None:
        self.outcomes = outcomes
        self.calls: list[tuple[str, Mapping[str, Any]]] = []

    def post(self, url: str, *, json: Mapping[str, Any]) -> FakeResponse:
        self.calls.append((url, json))
        outcome = self.outcomes.pop(0)
        if isinstance(outcome, BaseException):
            raise outcome
        return outcome


def success_payload() -> dict[str, Any]:
    return json.loads((FIXTURES / "telegram_send_message.json").read_text(encoding="utf-8"))


@pytest.mark.asyncio
async def test_send_success_marks_window_and_second_call_is_skipped() -> None:
    session = FakeSession([FakeResponse(200, success_payload())])
    client = TelegramClient("secret", -1001234567890, session=session)
    sent = await client.send_report(300_000, "report")
    skipped = await client.send_report(300_000, "report")
    assert sent is not None and sent.message_id == 42
    assert skipped is None
    assert len(session.calls) == 1
    assert "secret" in session.calls[0][0]


@pytest.mark.asyncio
async def test_malformed_success_is_not_sent_again() -> None:
    malformed = {"ok": True, "result": {"chat": {"id": 1}}}
    session = FakeSession([FakeResponse(200, malformed)])
    client = TelegramClient("secret", 1, session=session)
    with pytest.raises(TelegramError, match="message_id"):
        await client.send_report(300_000, "report")
    assert await client.send_report(300_000, "report") is None
    assert len(session.calls) == 1


@pytest.mark.asyncio
async def test_timeout_then_success_uses_configured_retry() -> None:
    delays: list[float] = []

    async def sleep(delay: float) -> None:
        delays.append(delay)

    session = FakeSession([TimeoutError(), FakeResponse(200, success_payload())])
    client = TelegramClient("secret", 1, session=session, sleep=sleep)
    assert await client.send_report(300_000, "report") is not None
    assert delays == [2.0]
    assert len(session.calls) == 2


@pytest.mark.asyncio
async def test_429_honors_server_retry_after() -> None:
    delays: list[float] = []

    async def sleep(delay: float) -> None:
        delays.append(delay)

    limited = {"ok": False, "parameters": {"retry_after": 7}}
    session = FakeSession([FakeResponse(429, limited), FakeResponse(200, success_payload())])
    client = TelegramClient("secret", 1, session=session, sleep=sleep)
    assert await client.send_report(300_000, "report") is not None
    assert delays == [7.0]


@pytest.mark.asyncio
async def test_three_failures_stop_and_degrade_health_without_leaking_token() -> None:
    health = IngestionHealth()

    async def sleep(_delay: float) -> None:
        return None

    session = FakeSession([aiohttp.ClientConnectionError()] * 3)
    client = TelegramClient("highly-secret", 1, session=session, sleep=sleep, health=health)
    with pytest.raises(TelegramError) as captured:
        await client.send_report(300_000, "report")
    assert len(session.calls) == 3
    assert health.telegram_failure_count == 1
    assert health.degraded
    assert "highly-secret" not in str(captured.value)


def test_send_message_fixture_parser() -> None:
    sent = parse_sent_message(success_payload())
    assert sent.message_id == 42
    assert sent.chat_id == -1001234567890
