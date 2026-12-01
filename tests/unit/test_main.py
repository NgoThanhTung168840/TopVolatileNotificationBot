"""D0 UT 02: bootstrap lifecycle starts and stops cleanly."""

from __future__ import annotations

import pytest

import app.main as main_module
from app.config import load_settings
from app.exceptions import ConfigurationError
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
    def fail_to_load_settings() -> None:
        raise ConfigurationError("Invalid configuration: required fields missing")

    monkeypatch.setattr(main_module, "load_settings", fail_to_load_settings)

    assert main([]) == 2
