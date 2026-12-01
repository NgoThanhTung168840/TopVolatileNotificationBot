import json
from decimal import Decimal
from pathlib import Path
from typing import Any, cast

import pytest

from app.binance.rest_client import BinanceRestClient
from app.binance.symbol_catalog import SymbolCatalog
from app.exceptions import BinancePayloadError, BinanceUnavailableError

FIXTURES = Path(__file__).parents[1] / "fixtures"


def load_json(name: str) -> Any:
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


def make_catalog() -> SymbolCatalog:
    return SymbolCatalog(
        cast(BinanceRestClient, object()),
        quote_asset="USDT",
        minimum_quote_volume=Decimal("5000000"),
        excluded_symbols=(),
        excluded_base_assets=("FDUSD",),
    )


def test_catalog_applies_all_filters_and_includes_equal_volume_threshold() -> None:
    entries = make_catalog().build(load_json("exchange_info.json"), load_json("ticker_24hr.json"))

    assert [entry.symbol for entry in entries] == ["BTCUSDT"]
    assert entries[0].quote_volume_24h == Decimal("5000000")


def test_catalog_excludes_explicit_symbol() -> None:
    catalog = SymbolCatalog(
        cast(BinanceRestClient, object()),
        quote_asset="USDT",
        minimum_quote_volume=Decimal("0"),
        excluded_symbols=("BTCUSDT",),
    )
    entries = catalog.build(load_json("exchange_info.json"), load_json("ticker_24hr.json"))
    assert "BTCUSDT" not in {entry.symbol for entry in entries}


def test_catalog_rejects_invalid_ticker_without_replacing_current_snapshot() -> None:
    catalog = make_catalog()
    valid_entries = catalog.build(load_json("exchange_info.json"), load_json("ticker_24hr.json"))
    catalog._entries = valid_entries  # verify atomic-publication invariant directly

    invalid = [{"symbol": "BTCUSDT", "quoteVolume": "invalid"}]
    with pytest.raises(BinancePayloadError):
        catalog.build(load_json("exchange_info.json"), invalid)

    assert catalog.entries == valid_entries


class FailingClient:
    async def exchange_info(self) -> dict[str, object]:
        raise BinanceUnavailableError("offline")

    async def ticker_24hr(self) -> list[dict[str, object]]:
        raise AssertionError("must not be called")


def test_refresh_failure_retains_last_good_catalog() -> None:
    catalog = make_catalog()
    catalog._entries = catalog.build(load_json("exchange_info.json"), load_json("ticker_24hr.json"))
    catalog._client = cast(BinanceRestClient, FailingClient())

    refresh = catalog.refresh()
    with pytest.raises(BinanceUnavailableError):
        refresh.send(None)

    assert [entry.symbol for entry in catalog.entries] == ["BTCUSDT"]
