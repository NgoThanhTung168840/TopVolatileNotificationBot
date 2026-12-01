from decimal import Decimal

import pytest

from app.exceptions import BinancePayloadError
from app.models import ExchangeSymbol, Ticker24h, parse_decimal


def test_exchange_symbol_uses_spot_permission_when_explicit_flag_missing() -> None:
    symbol = ExchangeSymbol.from_payload(
        {
            "symbol": "btcusdt",
            "status": "trading",
            "baseAsset": "btc",
            "quoteAsset": "usdt",
            "permissions": ["SPOT"],
        }
    )

    assert symbol.spot_trading_allowed is True
    assert symbol.symbol == "BTCUSDT"


@pytest.mark.parametrize("value", ["not-a-number", "NaN", "Infinity", True])
def test_parse_decimal_rejects_invalid_values(value: object) -> None:
    with pytest.raises(BinancePayloadError):
        parse_decimal(value, "quoteVolume")


def test_ticker_parses_quote_volume_exactly() -> None:
    ticker = Ticker24h.from_payload({"symbol": "BTCUSDT", "quoteVolume": "5000000.01"})
    assert ticker.quote_volume == Decimal("5000000.01")


def test_ticker_rejects_negative_volume() -> None:
    with pytest.raises(BinancePayloadError, match="must not be negative"):
        Ticker24h.from_payload({"symbol": "BTCUSDT", "quoteVolume": "-1"})
