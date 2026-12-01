from __future__ import annotations

from datetime import UTC, datetime

from app.health import HealthStatus, IngestionHealth


def test_health_transitions_remain_in_memory() -> None:
    health = IngestionHealth()
    connected_at = datetime(2026, 12, 2, tzinfo=UTC)
    event_at = datetime(2026, 12, 2, 0, 0, 1, tzinfo=UTC)

    assert health.status is HealthStatus.STARTING
    health.mark_connected(at=connected_at)
    health.mark_event(at=event_at)

    assert health.status is HealthStatus.HEALTHY
    assert not health.degraded
    assert health.last_connected_at == connected_at
    assert health.last_event_at == event_at

    health.mark_disconnect()
    assert health.status is HealthStatus.DEGRADED
    assert health.degraded
    assert health.disconnect_count == 1
    assert health.reconnect_count == 1
    assert health.last_error_at is not None

    health.mark_connected(at=connected_at)
    assert health.status is HealthStatus.HEALTHY
    assert not health.degraded
    assert health.disconnect_count == 1

    health.begin_shutdown()
    assert health.status is HealthStatus.STOPPING


def test_all_ingestion_failures_mark_degraded() -> None:
    health = IngestionHealth()

    health.mark_queue_overflow()
    health.mark_parse_error()
    health.mark_clock_skew(7.5)

    assert health.queue_overflow_count == 1
    assert health.parse_error_count == 1
    assert health.clock_skew_count == 1
    assert health.clock_skew_seconds == 7.5
    assert health.degraded
