"""Typed environment configuration with secret-safe validation errors."""

from __future__ import annotations

from decimal import Decimal
from pathlib import Path
from typing import Annotated, Any

from pydantic import Field, SecretStr, ValidationError, field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

from app.exceptions import ConfigurationError

PositiveInt = Annotated[int, Field(gt=0)]
NonNegativeInt = Annotated[int, Field(ge=0)]
PositiveDecimal = Annotated[Decimal, Field(gt=0)]
NonNegativeDecimal = Annotated[Decimal, Field(ge=0)]
Ratio = Annotated[Decimal, Field(gt=0, le=1)]
CsvTuple = Annotated[tuple[str, ...], NoDecode]


class Settings(BaseSettings):
    """Runtime settings loaded from environment variables and an optional .env file."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )

    APP_TIMEZONE: str = "Asia/Bangkok"

    BINANCE_REST_BASE_URL: str = "https://api.binance.com"
    BINANCE_WS_BASE_URL: str = "wss://stream.binance.com:9443"
    QUOTE_ASSET: str = "USDT"

    WINDOW_SECONDS: PositiveInt = 300
    SHORT_WINDOW_SECONDS: PositiveInt = 60
    BUCKET_SECONDS: PositiveInt = 1
    REPORT_INTERVAL_SECONDS: PositiveInt = 300
    REPORT_GRACE_SECONDS: NonNegativeInt = 2
    TOP_N: PositiveInt = 5
    PRELIMINARY_TOP_N: PositiveInt = 20

    MIN_24H_QUOTE_VOLUME: NonNegativeDecimal = Decimal("5000000")
    MIN_5M_QUOTE_VOLUME: NonNegativeDecimal = Decimal("0")
    MIN_5M_TRADE_COUNT: NonNegativeInt = 0
    MIN_DATA_COVERAGE_RATIO: Ratio = Decimal("0.80")
    MAX_SPREAD_PERCENT: NonNegativeDecimal = Decimal("0.05")

    CATALOG_REFRESH_SECONDS: PositiveInt = 21600
    LIQUIDITY_REFRESH_SECONDS: PositiveInt = 1800
    MAX_STREAMS_PER_CONNECTION: PositiveInt = 800
    QUEUE_MAX_SIZE: PositiveInt = 10000

    RECONNECT_BASE_SECONDS: PositiveDecimal = Decimal("1")
    RECONNECT_MAX_SECONDS: PositiveDecimal = Decimal("60")
    STABLE_CONNECTION_RESET_SECONDS: PositiveInt = 300
    ADMIN_ALERT_COOLDOWN_SECONDS: NonNegativeInt = 900

    EXCLUDED_SYMBOLS: CsvTuple = ()
    EXCLUDED_BASE_ASSETS: CsvTuple = ("USDC", "FDUSD", "TUSD", "USDP", "DAI")

    TELEGRAM_BOT_TOKEN: SecretStr
    TELEGRAM_CHAT_ID: int
    TELEGRAM_ADMIN_CHAT_ID: int | None = None
    TELEGRAM_PARSE_MODE: str = "HTML"

    SEND_STARTUP_NOTIFICATION: bool = True
    SEND_ADMIN_ALERTS: bool = True

    @field_validator("QUOTE_ASSET", "TELEGRAM_PARSE_MODE")
    @classmethod
    def normalize_uppercase(cls, value: str) -> str:
        """Normalize enum-like text configuration."""
        normalized = value.strip().upper()
        if not normalized:
            raise ValueError("must not be empty")
        return normalized

    @field_validator("EXCLUDED_SYMBOLS", "EXCLUDED_BASE_ASSETS", mode="before")
    @classmethod
    def parse_csv(cls, value: Any) -> tuple[str, ...]:
        """Accept comma-separated environment values or ordinary iterables."""
        if value is None or value == "":
            return ()
        if isinstance(value, str):
            return tuple(item.strip().upper() for item in value.split(",") if item.strip())
        if isinstance(value, (tuple, list, set)):
            return tuple(str(item).strip().upper() for item in value if str(item).strip())
        raise ValueError("must be a comma-separated string or sequence")

    @field_validator("BINANCE_REST_BASE_URL")
    @classmethod
    def validate_rest_url(cls, value: str) -> str:
        normalized = value.rstrip("/")
        if not normalized.startswith("https://"):
            raise ValueError("must use https")
        return normalized

    @field_validator("BINANCE_WS_BASE_URL")
    @classmethod
    def validate_ws_url(cls, value: str) -> str:
        normalized = value.rstrip("/")
        if not normalized.startswith("wss://"):
            raise ValueError("must use wss")
        return normalized

    @model_validator(mode="after")
    def validate_relationships(self) -> Settings:
        if self.SHORT_WINDOW_SECONDS > self.WINDOW_SECONDS:
            raise ValueError("SHORT_WINDOW_SECONDS must not exceed WINDOW_SECONDS")
        if self.PRELIMINARY_TOP_N < self.TOP_N:
            raise ValueError("PRELIMINARY_TOP_N must be greater than or equal to TOP_N")
        if self.RECONNECT_MAX_SECONDS < self.RECONNECT_BASE_SECONDS:
            raise ValueError("RECONNECT_MAX_SECONDS must not be lower than RECONNECT_BASE_SECONDS")
        return self


def _safe_validation_message(error: ValidationError) -> str:
    """Render validation errors without including rejected input values."""
    details = []
    for item in error.errors(include_url=False, include_input=False, include_context=False):
        location = ".".join(str(part) for part in item["loc"]) or "settings"
        details.append(f"{location}: {item['msg']}")
    return "Invalid configuration: " + "; ".join(details)


def load_settings(env_file: str | Path | None = ".env", **overrides: Any) -> Settings:
    """Load settings and translate Pydantic failures to a secret-safe domain exception."""
    try:
        # pydantic-settings accepts this runtime-only initialization keyword;
        # its generated constructor signature is intentionally stricter.
        return Settings(_env_file=env_file, **overrides)  # type: ignore[call-arg]
    except ValidationError as error:
        raise ConfigurationError(_safe_validation_message(error)) from error
