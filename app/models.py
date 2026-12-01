"""Domain models shared by Binance REST and the symbol catalog."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from typing import Any

from app.exceptions import BinancePayloadError


def parse_decimal(value: Any, field_name: str) -> Decimal:
    """Parse a finite Decimal without accepting booleans or malformed values."""
    if isinstance(value, bool):
        raise BinancePayloadError(f"{field_name} must be a decimal string")
    try:
        parsed = Decimal(str(value))
    except (InvalidOperation, ValueError) as error:
        raise BinancePayloadError(f"{field_name} must be a decimal string") from error
    if not parsed.is_finite():
        raise BinancePayloadError(f"{field_name} must be finite")
    return parsed


@dataclass(frozen=True, slots=True)
class ExchangeSymbol:
    """Subset of exchangeInfo needed to decide whether a symbol is eligible."""

    symbol: str
    status: str
    base_asset: str
    quote_asset: str
    spot_trading_allowed: bool

    @classmethod
    def from_payload(cls, payload: Any) -> ExchangeSymbol:
        if not isinstance(payload, dict):
            raise BinancePayloadError("exchangeInfo symbol must be an object")
        try:
            symbol = str(payload["symbol"]).upper()
            status = str(payload["status"]).upper()
            base_asset = str(payload["baseAsset"]).upper()
            quote_asset = str(payload["quoteAsset"]).upper()
        except KeyError as error:
            raise BinancePayloadError(f"exchangeInfo symbol missing {error.args[0]}") from error
        permissions = payload.get("permissions", [])
        permission_spot = isinstance(permissions, list) and "SPOT" in permissions
        explicit_allowed = payload.get("isSpotTradingAllowed")
        spot_trading_allowed = (
            explicit_allowed if isinstance(explicit_allowed, bool) else permission_spot
        )
        if not all((symbol, status, base_asset, quote_asset)):
            raise BinancePayloadError("exchangeInfo symbol contains an empty identifier")
        return cls(symbol, status, base_asset, quote_asset, spot_trading_allowed)


@dataclass(frozen=True, slots=True)
class Ticker24h:
    """Liquidity fields from the 24-hour ticker response."""

    symbol: str
    quote_volume: Decimal

    @classmethod
    def from_payload(cls, payload: Any) -> Ticker24h:
        if not isinstance(payload, dict):
            raise BinancePayloadError("24hr ticker must be an object")
        try:
            symbol = str(payload["symbol"]).upper()
            quote_volume = parse_decimal(payload["quoteVolume"], "quoteVolume")
        except KeyError as error:
            raise BinancePayloadError(f"24hr ticker missing {error.args[0]}") from error
        if not symbol:
            raise BinancePayloadError("24hr ticker symbol must not be empty")
        if quote_volume < 0:
            raise BinancePayloadError("quoteVolume must not be negative")
        return cls(symbol=symbol, quote_volume=quote_volume)


@dataclass(frozen=True, slots=True)
class CatalogEntry:
    """A Spot symbol approved for real-time subscription."""

    symbol: str
    base_asset: str
    quote_asset: str
    quote_volume_24h: Decimal


@dataclass(frozen=True, slots=True)
class BookTicker:
    """Best bid and ask returned by Binance bookTicker."""

    symbol: str
    bid_price: Decimal
    ask_price: Decimal

    @classmethod
    def from_payload(cls, payload: Any) -> BookTicker:
        if not isinstance(payload, dict):
            raise BinancePayloadError("bookTicker must be an object")
        try:
            symbol = str(payload["symbol"]).upper()
            bid_price = parse_decimal(payload["bidPrice"], "bidPrice")
            ask_price = parse_decimal(payload["askPrice"], "askPrice")
        except KeyError as error:
            raise BinancePayloadError(f"bookTicker missing {error.args[0]}") from error
        if not symbol:
            raise BinancePayloadError("bookTicker symbol must not be empty")
        return cls(symbol=symbol, bid_price=bid_price, ask_price=ask_price)
