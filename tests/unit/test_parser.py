from __future__ import annotations

import json
from decimal import Decimal
from pathlib import Path

import pytest

from app.binance.parser import parse_kline_message
from app.exceptions import MarketDataError

FIXTURES = Path(__file__).parents[1] / "fixtures"


def load_fixture(name: str) -> dict[str, object]:
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


def test_parses_closed_raw_kline_contract() -> None:
    result = parse_kline_message(load_fixture("kline_1s_closed.json"))

    assert result is not None
    assert result.symbol == "BTCUSDT"
    assert result.event_time_ms == 1672515782136
    assert result.bucket.open_time_ms == 1672515782000
    assert result.bucket.close_time_ms == 1672515782999
    assert result.bucket.open == Decimal("16500.00")
    assert result.bucket.high == Decimal("16502.00")
    assert result.bucket.low == Decimal("16499.50")
    assert result.bucket.close == Decimal("16501.00")
    assert result.bucket.quote_volume == Decimal("20625.50")
    assert result.bucket.trade_count == 6


def test_parses_combined_stream_wrapper() -> None:
    result = parse_kline_message(load_fixture("combined_kline.json"))
    assert result is not None
    assert result.symbol == "BTCUSDT"


def test_ignores_open_kline() -> None:
    assert parse_kline_message(load_fixture("kline_1s_open.json")) is None


def test_ignores_non_kline_and_non_one_second_events() -> None:
    assert parse_kline_message({"e": "24hrTicker"}) is None
    payload = load_fixture("kline_1s_closed.json")
    assert isinstance(payload["k"], dict)
    payload["k"]["i"] = "1m"
    assert parse_kline_message(payload) is None


@pytest.mark.parametrize(
    ("field", "value"),
    [("h", "1"), ("l", "0"), ("o", "NaN"), ("q", "-1"), ("n", -1)],
)
def test_rejects_invalid_kline_fields(field: str, value: object) -> None:
    payload = load_fixture("kline_1s_closed.json")
    assert isinstance(payload["k"], dict)
    payload["k"][field] = value
    with pytest.raises(MarketDataError):
        parse_kline_message(payload)


def test_rejects_invalid_json() -> None:
    with pytest.raises(MarketDataError):
        parse_kline_message("not-json")
