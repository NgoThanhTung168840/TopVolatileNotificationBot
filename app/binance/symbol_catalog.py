"""Build and safely refresh the eligible Binance Spot USDT symbol catalog."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from decimal import Decimal
from typing import Any

from app.binance.rest_client import BinanceRestClient
from app.exceptions import BinancePayloadError
from app.models import CatalogEntry, ExchangeSymbol, Ticker24h


class SymbolCatalog:
    """Atomically publish a filtered catalog while retaining the last good snapshot."""

    def __init__(
        self,
        client: BinanceRestClient,
        *,
        quote_asset: str,
        minimum_quote_volume: Decimal,
        excluded_symbols: Sequence[str] = (),
        excluded_base_assets: Sequence[str] = (),
    ) -> None:
        self._client = client
        self._quote_asset = quote_asset.upper()
        self._minimum_quote_volume = minimum_quote_volume
        self._excluded_symbols = frozenset(item.upper() for item in excluded_symbols)
        self._excluded_base_assets = frozenset(item.upper() for item in excluded_base_assets)
        self._entries: tuple[CatalogEntry, ...] = ()

    @property
    def entries(self) -> tuple[CatalogEntry, ...]:
        return self._entries

    async def refresh(self) -> tuple[CatalogEntry, ...]:
        """Fetch both sources and replace state only after full validation succeeds."""
        exchange_info = await self._client.exchange_info()
        tickers = await self._client.ticker_24hr()
        new_entries = self.build(exchange_info, tickers)
        self._entries = new_entries
        return new_entries

    def build(
        self,
        exchange_info: Mapping[str, Any],
        ticker_payloads: Sequence[Mapping[str, Any]],
    ) -> tuple[CatalogEntry, ...]:
        symbols_payload = exchange_info.get("symbols")
        if not isinstance(symbols_payload, list):
            raise BinancePayloadError("exchangeInfo response missing symbols array")
        symbols = tuple(ExchangeSymbol.from_payload(item) for item in symbols_payload)
        tickers = tuple(Ticker24h.from_payload(item) for item in ticker_payloads)
        liquidity = {ticker.symbol: ticker.quote_volume for ticker in tickers}
        entries: list[CatalogEntry] = []
        for symbol in symbols:
            quote_volume = liquidity.get(symbol.symbol)
            if not self._eligible(symbol, quote_volume):
                continue
            assert quote_volume is not None
            entries.append(
                CatalogEntry(
                    symbol=symbol.symbol,
                    base_asset=symbol.base_asset,
                    quote_asset=symbol.quote_asset,
                    quote_volume_24h=quote_volume,
                )
            )
        return tuple(sorted(entries, key=lambda entry: entry.symbol))

    def _eligible(self, symbol: ExchangeSymbol, quote_volume: Decimal | None) -> bool:
        return (
            symbol.status == "TRADING"
            and symbol.quote_asset == self._quote_asset
            and symbol.spot_trading_allowed
            and symbol.symbol not in self._excluded_symbols
            and symbol.base_asset not in self._excluded_base_assets
            and quote_volume is not None
            and quote_volume >= self._minimum_quote_volume
        )
