from __future__ import annotations

import asyncio

import pytest

from app.scheduling.report_scheduler import ReportScheduler, ReportScheduleState, next_report_at_ms


def test_next_report_aligns_to_epoch_boundary_plus_grace() -> None:
    now_ms = (10 * 3600 + 3 * 60 + 17) * 1000
    expected = (10 * 3600 + 5 * 60 + 2) * 1000
    assert next_report_at_ms(now_ms, 300, 2) == expected


def test_exact_boundary_uses_current_window_grace() -> None:
    boundary = (10 * 3600 + 5 * 60) * 1000
    assert next_report_at_ms(boundary, 300, 2) == boundary + 2000


@pytest.mark.asyncio
async def test_shared_state_prevents_duplicate_after_scheduler_recreation() -> None:
    state = ReportScheduleState()
    calls = 0

    async def send() -> bool:
        nonlocal calls
        calls += 1
        return True

    assert await ReportScheduler(state).trigger(300_000, send)
    assert not await ReportScheduler(state).trigger(300_000, send)
    assert calls == 1


@pytest.mark.asyncio
async def test_concurrent_triggers_allow_one_send() -> None:
    scheduler = ReportScheduler()
    calls = 0

    async def send() -> bool:
        nonlocal calls
        calls += 1
        await asyncio.sleep(0)
        return True

    results = await asyncio.gather(
        scheduler.trigger(300_000, send), scheduler.trigger(300_000, send)
    )
    assert results == [True, False]
    assert calls == 1
