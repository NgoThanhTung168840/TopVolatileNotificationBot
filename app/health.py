"""Small in-memory health state shared by runtime components."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from enum import StrEnum


class HealthStatus(StrEnum):
    """Coarse process state suitable for an admin notification."""

    STARTING = "starting"
    HEALTHY = "healthy"
    DEGRADED = "degraded"
    STOPPING = "stopping"


@dataclass(slots=True)
class IngestionHealth:
    """Counters that make data degradation explicit without writing logs."""

    degraded: bool = False
    queue_overflow_count: int = 0
    disconnect_count: int = 0
    parse_error_count: int = 0
    telegram_failure_count: int = 0
    reconnect_count: int = 0
    clock_skew_count: int = 0
    clock_skew_seconds: float = 0.0
    status: HealthStatus = HealthStatus.STARTING
    last_connected_at: datetime | None = None
    last_event_at: datetime | None = None
    last_error_at: datetime | None = None

    def mark_connected(self, *, at: datetime | None = None) -> None:
        """Record a successful connection without hiding earlier counters."""
        now = at or datetime.now(UTC)
        self.status = HealthStatus.HEALTHY
        self.degraded = False
        self.last_connected_at = now

    def mark_event(self, *, at: datetime | None = None) -> None:
        """Record the latest valid market-data event."""
        self.last_event_at = at or datetime.now(UTC)

    def begin_shutdown(self) -> None:
        """Expose a shutdown transition to in-process health consumers."""
        self.status = HealthStatus.STOPPING

    def _mark_degraded(self, *, at: datetime | None = None) -> None:
        self.degraded = True
        self.status = HealthStatus.DEGRADED
        self.last_error_at = at or datetime.now(UTC)

    def mark_queue_overflow(self) -> None:
        self._mark_degraded()
        self.queue_overflow_count += 1

    def mark_disconnect(self) -> None:
        self._mark_degraded()
        self.disconnect_count += 1
        self.reconnect_count += 1

    def mark_parse_error(self) -> None:
        self._mark_degraded()
        self.parse_error_count += 1

    def mark_telegram_failure(self) -> None:
        self._mark_degraded()
        self.telegram_failure_count += 1

    def mark_clock_skew(self, seconds: float) -> None:
        """Record an observed wall-clock difference for the health monitor."""
        self._mark_degraded()
        self.clock_skew_count += 1
        self.clock_skew_seconds = seconds
