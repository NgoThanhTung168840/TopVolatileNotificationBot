"""D0 UT 02: bootstrap lifecycle starts and stops cleanly."""

from __future__ import annotations

import pytest

from app.config import load_settings
from app.main import main, run


def test_run_exits_without_network() -> None:
    settings = load_settings(
        None,
        TELEGRAM_BOT_TOKEN="placeholder",
        TELEGRAM_CHAT_ID=-1,
    )

    assert run(settings) is None


def test_main_returns_configuration_error_without_required_environment(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("TELEGRAM_BOT_TOKEN", raising=False)
    monkeypatch.delenv("TELEGRAM_CHAT_ID", raising=False)

    assert main([]) == 2
