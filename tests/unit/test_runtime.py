from __future__ import annotations

import pytest

from app.runtime import AdminAlertCooldown, FullJitterBackoff, ShutdownController


def test_full_jitter_backoff_grows_caps_and_resets() -> None:
    caps: list[float] = []

    def select_cap(lower: float, upper: float) -> float:
        assert lower == 0
        caps.append(upper)
        return upper

    backoff = FullJitterBackoff(1, 4, random_between=select_cap)

    assert [backoff.next_delay() for _ in range(5)] == [1, 2, 4, 4, 4]
    assert caps == [1, 2, 4, 4, 4]
    assert backoff.attempt == 5

    backoff.reset()
    assert backoff.attempt == 0
    assert backoff.next_delay() == 1


@pytest.mark.parametrize(
    ("base", "maximum"),
    [(0, 1), (-1, 1), (2, 1)],
)
def test_full_jitter_backoff_rejects_invalid_bounds(base: float, maximum: float) -> None:
    with pytest.raises(ValueError):
        FullJitterBackoff(base, maximum)


def test_admin_alert_cooldown_is_independent_per_key() -> None:
    cooldown = AdminAlertCooldown(60)

    assert cooldown.should_send("websocket", now=100)
    assert not cooldown.should_send("websocket", now=159.999)
    assert cooldown.should_send("telegram", now=110)
    assert cooldown.should_send("websocket", now=160)

    cooldown.clear("websocket")
    assert cooldown.should_send("websocket", now=161)


def test_stop_controller_is_idempotent() -> None:
    shutdown = ShutdownController()

    assert shutdown.request_stop("SIGTERM")
    assert not shutdown.request_stop("SIGINT")
    assert shutdown.reason == "SIGTERM"
    assert shutdown.event.is_set()
