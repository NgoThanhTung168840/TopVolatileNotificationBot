"""D0 UT 03 and security checks for typed configuration."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from app.config import load_settings
from app.exceptions import ConfigurationError


def test_valid_configuration_is_normalized() -> None:
    settings = load_settings(
        None,
        TELEGRAM_BOT_TOKEN="unit-test-placeholder",
        TELEGRAM_CHAT_ID="-5549401515",
        QUOTE_ASSET="usdt",
        EXCLUDED_SYMBOLS="btcusdt, ethusdt",
    )

    assert settings.QUOTE_ASSET == "USDT"
    assert settings.TELEGRAM_CHAT_ID == -5549401515
    assert settings.EXCLUDED_SYMBOLS == ("BTCUSDT", "ETHUSDT")
    assert "unit-test-placeholder" not in repr(settings)


def test_dotenv_accepts_csv_exclusion_lists(tmp_path: Path) -> None:
    env_file = tmp_path / ".env"
    env_file.write_text(
        "TELEGRAM_BOT_TOKEN=unit-test-placeholder\n"
        "TELEGRAM_CHAT_ID=-1001234567890\n"
        "EXCLUDED_SYMBOLS=BTCUSDT,ETHUSDT\n"
        "EXCLUDED_BASE_ASSETS=USDC,FDUSD\n",
        encoding="utf-8",
    )

    settings = load_settings(env_file)

    assert settings.EXCLUDED_SYMBOLS == ("BTCUSDT", "ETHUSDT")
    assert settings.EXCLUDED_BASE_ASSETS == ("USDC", "FDUSD")


def test_missing_required_configuration_has_secret_safe_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("TELEGRAM_BOT_TOKEN", raising=False)
    monkeypatch.delenv("TELEGRAM_CHAT_ID", raising=False)

    with pytest.raises(ConfigurationError) as captured:
        load_settings(None)

    message = str(captured.value)
    assert "TELEGRAM_BOT_TOKEN" in message
    assert "TELEGRAM_CHAT_ID" in message
    assert "input_value" not in message


def test_invalid_relationship_is_rejected() -> None:
    with pytest.raises(ConfigurationError, match="SHORT_WINDOW_SECONDS"):
        load_settings(
            None,
            TELEGRAM_BOT_TOKEN="placeholder",
            TELEGRAM_CHAT_ID=-1,
            WINDOW_SECONDS=60,
            SHORT_WINDOW_SECONDS=300,
        )


def test_repository_does_not_contain_telegram_token_pattern() -> None:
    root = Path(__file__).parents[2]
    token_pattern = re.compile(r"\b\d{8,12}:[A-Za-z0-9_-]{30,}\b")
    allowed_suffixes = {".py", ".toml", ".md", ".example", ".gitignore"}
    candidates = list(root.glob("*"))
    for directory in (root / "app", root / "tests", root / "docs"):
        candidates.extend(directory.rglob("*"))

    for path in candidates:
        if not path.is_file() or path.suffix not in allowed_suffixes:
            continue
        assert token_pattern.search(path.read_text(encoding="utf-8")) is None, str(path)
