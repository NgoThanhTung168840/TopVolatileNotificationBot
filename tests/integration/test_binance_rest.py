import asyncio
import json
from collections.abc import Mapping
from decimal import Decimal
from pathlib import Path
from typing import Any, cast

import aiohttp
import pytest

from app.binance.rest_client import BinanceRestClient
from app.binance.symbol_catalog import SymbolCatalog
from app.exceptions import BinanceIpBanError, BinanceRateLimitError, BinanceUnavailableError

BASE_URL = "https://api.binance.test"
FIXTURES = Path(__file__).parents[1] / "fixtures"


def fixture(name: str) -> object:
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


class FakeResponse:
    def __init__(
        self,
        *,
        status: int = 200,
        payload: object = None,
        body: str = "",
        headers: Mapping[str, str] | None = None,
    ) -> None:
        self.status = status
        self.payload = payload
        self.body = body
        self.headers = dict(headers or {})

    async def __aenter__(self) -> "FakeResponse":
        return self

    async def __aexit__(self, *_args: object) -> None:
        return None

    async def json(self, *, content_type: object = None) -> object:
        return self.payload

    async def text(self) -> str:
        return self.body


class FakeSession:
    def __init__(self, *outcomes: FakeResponse | BaseException) -> None:
        self.outcomes = list(outcomes)
        self.requested_urls: list[str] = []
        self.requested_kwargs: list[dict[str, Any]] = []
        self.closed = False

    def get(self, url: str, **kwargs: Any) -> FakeResponse:
        self.requested_urls.append(url)
        self.requested_kwargs.append(kwargs)
        outcome = self.outcomes.pop(0)
        if isinstance(outcome, BaseException):
            raise outcome
        return outcome


def client_with(
    *outcomes: FakeResponse | BaseException,
    max_attempts: int = 3,
    sleep: Any = asyncio.sleep,
) -> tuple[BinanceRestClient, FakeSession]:
    session = FakeSession(*outcomes)
    client = BinanceRestClient(
        BASE_URL,
        session=cast(aiohttp.ClientSession, session),
        max_attempts=max_attempts,
        sleep=sleep,
    )
    return client, session


@pytest.mark.asyncio
async def test_mock_rest_builds_expected_catalog() -> None:
    client, session = client_with(
        FakeResponse(payload=fixture("exchange_info.json")),
        FakeResponse(payload=fixture("ticker_24hr.json")),
    )
    catalog = SymbolCatalog(
        client,
        quote_asset="USDT",
        minimum_quote_volume=Decimal("5000000"),
        excluded_base_assets=("FDUSD",),
    )

    entries = await catalog.refresh()

    assert [entry.symbol for entry in entries] == ["BTCUSDT"]
    assert session.requested_urls == [
        f"{BASE_URL}/api/v3/exchangeInfo",
        f"{BASE_URL}/api/v3/ticker/24hr",
    ]


@pytest.mark.asyncio
async def test_book_ticker_sends_one_symbols_query_and_parses_quotes() -> None:
    client, session = client_with(FakeResponse(payload=fixture("book_ticker.json")))

    quotes = await client.book_ticker(["coin01usdt", "COIN02USDT", "COIN01USDT"])

    assert [quote.symbol for quote in quotes][:2] == ["COIN01USDT", "COIN02USDT"]
    assert session.requested_urls == [f"{BASE_URL}/api/v3/ticker/bookTicker"]
    assert session.requested_kwargs[0]["params"] == {"symbols": '["COIN01USDT","COIN02USDT"]'}


@pytest.mark.asyncio
async def test_429_honors_retry_after_then_succeeds() -> None:
    sleeps: list[float] = []

    async def record_sleep(delay: float) -> None:
        sleeps.append(delay)

    client, _ = client_with(
        FakeResponse(status=429, headers={"Retry-After": "3"}),
        FakeResponse(payload={}),
        sleep=record_sleep,
    )
    await client.ping()

    assert sleeps == [3.0]


@pytest.mark.asyncio
async def test_429_stops_after_bounded_retries() -> None:
    async def no_sleep(_delay: float) -> None:
        return None

    client, _ = client_with(
        FakeResponse(status=429),
        FakeResponse(status=429),
        max_attempts=2,
        sleep=no_sleep,
    )
    with pytest.raises(BinanceRateLimitError):
        await client.ping()


@pytest.mark.asyncio
async def test_418_fails_immediately_without_retry() -> None:
    client, session = client_with(
        FakeResponse(status=418, headers={"Retry-After": "30"}),
        FakeResponse(payload={}),
    )
    with pytest.raises(BinanceIpBanError, match="30"):
        await client.ping()

    assert len(session.outcomes) == 1


@pytest.mark.asyncio
async def test_500_retries_then_recovers() -> None:
    sleeps: list[float] = []

    async def record_sleep(delay: float) -> None:
        sleeps.append(delay)

    client, _ = client_with(
        FakeResponse(status=500, body="temporary"),
        FakeResponse(payload={}),
        sleep=record_sleep,
    )
    await client.ping()

    assert sleeps == [1.0]


@pytest.mark.asyncio
async def test_timeout_retries_then_reports_unavailable() -> None:
    async def no_sleep(_delay: float) -> None:
        return None

    client, _ = client_with(
        TimeoutError(),
        aiohttp.ClientConnectionError(),
        max_attempts=2,
        sleep=no_sleep,
    )
    with pytest.raises(BinanceUnavailableError):
        await client.ping()
