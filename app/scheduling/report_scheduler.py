"""Deterministic epoch-aligned report scheduling helpers."""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field


def next_report_at_ms(now_ms: int, interval_seconds: int, grace_seconds: int) -> int:
    """Return the next boundary plus grace, or the current pending grace point."""
    if now_ms < 0 or interval_seconds <= 0 or grace_seconds < 0:
        raise ValueError("invalid scheduler timing")
    width = interval_seconds * 1000
    grace = grace_seconds * 1000
    boundary = (now_ms // width) * width
    scheduled = boundary + grace
    return scheduled if now_ms <= scheduled else boundary + width + grace


@dataclass(slots=True)
class ReportScheduleState:
    """In-memory state can be shared across scheduler recreation in one process."""

    completed_windows: set[int] = field(default_factory=set)
    locks: dict[int, asyncio.Lock] = field(default_factory=dict)


class ReportScheduler:
    def __init__(self, state: ReportScheduleState | None = None) -> None:
        self.state = state or ReportScheduleState()

    async def trigger(self, window_end_ms: int, send: Callable[[], Awaitable[bool]]) -> bool:
        """Let one concurrent trigger send and remember only confirmed success."""
        lock = self.state.locks.setdefault(window_end_ms, asyncio.Lock())
        async with lock:
            if window_end_ms in self.state.completed_windows:
                return False
            successful = await send()
            if successful:
                self.state.completed_windows.add(window_end_ms)
                self.state.locks.pop(window_end_ms, None)
            return successful
