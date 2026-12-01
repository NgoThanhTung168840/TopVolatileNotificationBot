"""Runtime primitives for reconnects, shutdown, and alert suppression."""

from __future__ import annotations

import asyncio
import random
import signal
import time
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field


@dataclass(slots=True)
class FullJitterBackoff:
    """Capped exponential backoff using AWS-style full jitter."""

    base_seconds: float
    max_seconds: float
    random_between: Callable[[float, float], float] = random.uniform
    attempt: int = 0

    def __post_init__(self) -> None:
        if self.base_seconds <= 0:
            raise ValueError("base_seconds must be positive")
        if self.max_seconds < self.base_seconds:
            raise ValueError("max_seconds must be greater than or equal to base_seconds")

    def next_delay(self) -> float:
        cap = min(self.max_seconds, self.base_seconds * (2**self.attempt))
        self.attempt = min(self.attempt + 1, 30)
        return self.random_between(0.0, cap)

    def reset(self) -> None:
        self.attempt = 0


@dataclass(slots=True)
class AdminAlertCooldown:
    """Keep alert cooldown state in memory, keyed by failure category."""

    cooldown_seconds: float
    clock: Callable[[], float] = time.monotonic
    _last_sent: dict[str, float] = field(default_factory=dict, init=False)

    def __post_init__(self) -> None:
        if self.cooldown_seconds < 0:
            raise ValueError("cooldown_seconds must not be negative")

    def should_send(self, key: str, *, now: float | None = None) -> bool:
        """Reserve the cooldown slot and report whether the alert may be sent."""
        if not key:
            raise ValueError("key must not be empty")
        timestamp = self.clock() if now is None else now
        previous = self._last_sent.get(key)
        if previous is not None and timestamp - previous < self.cooldown_seconds:
            return False
        self._last_sent[key] = timestamp
        return True

    def clear(self, key: str) -> None:
        self._last_sent.pop(key, None)


class ShutdownController:
    """Idempotent shutdown signal shared by asynchronous runtime tasks."""

    def __init__(self) -> None:
        self.event = asyncio.Event()
        self.reason: str | None = None

    def request_stop(self, reason: str = "requested") -> bool:
        if self.event.is_set():
            return False
        self.reason = reason
        self.event.set()
        return True

    async def wait(self) -> str:
        await self.event.wait()
        return self.reason or "requested"

    def install_signal_handlers(self, loop: asyncio.AbstractEventLoop) -> None:
        """Install portable SIGINT/SIGTERM handlers when the loop supports them."""
        for handled_signal in (signal.SIGINT, signal.SIGTERM):
            try:
                loop.add_signal_handler(
                    handled_signal,
                    self.request_stop,
                    handled_signal.name,
                )
            except (NotImplementedError, RuntimeError):
                # ProactorEventLoop on Windows does not implement this API.
                continue


async def cancel_tasks(tasks: Iterable[asyncio.Task[object]]) -> None:
    """Cancel and await owned tasks so shutdown does not leak pending work."""
    owned = tuple(tasks)
    for task in owned:
        if not task.done():
            task.cancel()
    if owned:
        await asyncio.gather(*owned, return_exceptions=True)
