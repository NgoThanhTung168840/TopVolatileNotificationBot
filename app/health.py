"""Small in-memory health state shared by ingestion components."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(slots=True)
class IngestionHealth:
    """Counters that make data degradation explicit without writing logs."""

    degraded: bool = False
    queue_overflow_count: int = 0
    disconnect_count: int = 0
    parse_error_count: int = 0
    telegram_failure_count: int = 0

    def mark_queue_overflow(self) -> None:
        self.degraded = True
        self.queue_overflow_count += 1

    def mark_disconnect(self) -> None:
        self.degraded = True
        self.disconnect_count += 1

    def mark_parse_error(self) -> None:
        self.degraded = True
        self.parse_error_count += 1

    def mark_telegram_failure(self) -> None:
        self.degraded = True
        self.telegram_failure_count += 1
