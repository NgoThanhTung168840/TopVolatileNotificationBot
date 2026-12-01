"""Strict parser for Binance Spot combined kline streams."""

from __future__ import annotations

import json
from collections.abc import Mapping
from decimal import Decimal, InvalidOperation
from typing import Any

from app.exceptions import MarketDataError
from app.market.bucket_store import BucketUpdate, SecondBucket


def parse_kline_message(message: str | bytes | Mapping[str, Any]) -> BucketUpdate | None:
    """Parse a raw or combined Binance message.

    Open klines intentionally return ``None`` because only finalized one-second
    buckets are allowed into the ranking window.
    """
    payload = _decode(message)
    data = payload.get("data", payload)
    if not isinstance(data, Mapping):
        raise MarketDataError("WebSocket data must be an object")
    if data.get("e") != "kline":
        return None

    kline = data.get("k")
    if not isinstance(kline, Mapping):
        raise MarketDataError("Kline event is missing the k payload")
    if kline.get("i") != "1s":
        return None
    if kline.get("x") is not True:
        return None

    try:
        symbol = _required_text(kline, "s").upper()
        event_time_ms = _required_int(data, "E")
        open_time_ms = _required_int(kline, "t")
        close_time_ms = _required_int(kline, "T")
        open_price = _required_decimal(kline, "o")
        high = _required_decimal(kline, "h")
        low = _required_decimal(kline, "l")
        close = _required_decimal(kline, "c")
        quote_volume = _required_decimal(kline, "q")
        trade_count = _required_int(kline, "n")
    except (KeyError, TypeError, ValueError, InvalidOperation) as error:
        raise MarketDataError("Kline event contains invalid required fields") from error

    if open_time_ms < 0 or close_time_ms < open_time_ms:
        raise MarketDataError("Kline timestamps are invalid")
    if min(open_price, high, low, close) <= 0:
        raise MarketDataError("Kline prices must be positive")
    if high < low or high < max(open_price, close) or low > min(open_price, close):
        raise MarketDataError("Kline OHLC values are inconsistent")
    if quote_volume < 0 or trade_count < 0:
        raise MarketDataError("Kline volume and trade count must be non-negative")

    return BucketUpdate(
        symbol=symbol,
        event_time_ms=event_time_ms,
        bucket=SecondBucket(
            open_time_ms=open_time_ms,
            close_time_ms=close_time_ms,
            open=open_price,
            high=high,
            low=low,
            close=close,
            quote_volume=quote_volume,
            trade_count=trade_count,
        ),
    )


def _decode(message: str | bytes | Mapping[str, Any]) -> Mapping[str, Any]:
    if isinstance(message, Mapping):
        return message
    try:
        decoded = json.loads(message)
    except (json.JSONDecodeError, UnicodeDecodeError) as error:
        raise MarketDataError("WebSocket message is not valid JSON") from error
    if not isinstance(decoded, Mapping):
        raise MarketDataError("WebSocket message must be a JSON object")
    return decoded


def _required_text(data: Mapping[str, Any], key: str) -> str:
    value = data[key]
    if not isinstance(value, str) or not value.strip():
        raise ValueError(key)
    return value.strip()


def _required_int(data: Mapping[str, Any], key: str) -> int:
    value = data[key]
    if isinstance(value, bool):
        raise ValueError(key)
    return int(value)


def _required_decimal(data: Mapping[str, Any], key: str) -> Decimal:
    value = Decimal(str(data[key]))
    if not value.is_finite():
        raise ValueError(key)
    return value
