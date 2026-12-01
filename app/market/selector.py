"""Deterministic preliminary and final candidate selection."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from decimal import Decimal
from typing import Protocol

from app.market.metrics import WindowMetrics
from app.models import BookTicker

HUNDRED = Decimal("100")


class BookTickerClient(Protocol):
    async def book_ticker(self, symbols: Sequence[str]) -> tuple[BookTicker, ...]: ...


@dataclass(frozen=True, slots=True)
class CandidateInput:
    symbol: str
    metrics: WindowMetrics
    quote_volume_24h: Decimal


@dataclass(frozen=True, slots=True)
class RankedCandidate:
    symbol: str
    rank: int
    metrics: WindowMetrics
    quote_volume_24h: Decimal
    bid_price: Decimal
    ask_price: Decimal
    spread_percent: Decimal


def calculate_spread(quote: BookTicker) -> Decimal | None:
    """Return raw spread percent, or None when the quote is not tradable."""
    if quote.bid_price <= 0 or quote.ask_price <= 0 or quote.ask_price < quote.bid_price:
        return None
    midpoint = (quote.ask_price + quote.bid_price) / Decimal("2")
    return (quote.ask_price - quote.bid_price) / midpoint * HUNDRED


class CandidateSelector:
    """Apply mandatory filters, fetch spread once, then choose a stable Top N."""

    def __init__(
        self,
        client: BookTickerClient,
        *,
        minimum_coverage_ratio: Decimal,
        minimum_quote_volume_24h: Decimal,
        minimum_quote_volume_5m: Decimal = Decimal("0"),
        minimum_trade_count_5m: int = 0,
        maximum_spread_percent: Decimal,
        preliminary_top_n: int = 20,
        top_n: int = 5,
    ) -> None:
        if preliminary_top_n < top_n:
            raise ValueError("preliminary_top_n must be at least top_n")
        if top_n < 1:
            raise ValueError("top_n must be positive")
        self._client = client
        self._minimum_coverage_ratio = minimum_coverage_ratio
        self._minimum_quote_volume_24h = minimum_quote_volume_24h
        self._minimum_quote_volume_5m = minimum_quote_volume_5m
        self._minimum_trade_count_5m = minimum_trade_count_5m
        self._maximum_spread_percent = maximum_spread_percent
        self._preliminary_top_n = preliminary_top_n
        self._top_n = top_n

    def preliminary(self, inputs: Sequence[CandidateInput]) -> tuple[CandidateInput, ...]:
        eligible = (item for item in inputs if self._eligible(item))
        ordered = sorted(
            eligible,
            key=lambda item: (
                -item.metrics.swing_5m,
                -item.metrics.quote_volume_5m,
                -item.metrics.trade_count_5m,
                item.symbol,
            ),
        )
        return tuple(ordered[: self._preliminary_top_n])

    async def select(self, inputs: Sequence[CandidateInput]) -> tuple[RankedCandidate, ...]:
        preliminary = self.preliminary(inputs)
        if not preliminary:
            return ()
        quotes = await self._client.book_ticker([item.symbol for item in preliminary])
        return self.finalize(preliminary, quotes)

    def finalize(
        self,
        preliminary: Sequence[CandidateInput],
        quotes: Sequence[BookTicker],
    ) -> tuple[RankedCandidate, ...]:
        quote_by_symbol: Mapping[str, BookTicker] = {quote.symbol: quote for quote in quotes}
        verified: list[tuple[CandidateInput, BookTicker, Decimal]] = []
        for item in preliminary:
            quote = quote_by_symbol.get(item.symbol)
            if quote is None:
                continue
            spread = calculate_spread(quote)
            if spread is None or spread > self._maximum_spread_percent:
                continue
            verified.append((item, quote, spread))
        verified.sort(
            key=lambda value: (
                -value[0].metrics.swing_5m,
                -value[0].metrics.quote_volume_5m,
                value[2],
                -value[0].metrics.trade_count_5m,
                -value[0].metrics.coverage_ratio,
                value[0].symbol,
            )
        )
        return tuple(
            RankedCandidate(
                symbol=item.symbol,
                rank=rank,
                metrics=item.metrics,
                quote_volume_24h=item.quote_volume_24h,
                bid_price=quote.bid_price,
                ask_price=quote.ask_price,
                spread_percent=spread,
            )
            for rank, (item, quote, spread) in enumerate(verified[: self._top_n], start=1)
        )

    def _eligible(self, item: CandidateInput) -> bool:
        metrics = item.metrics
        return (
            bool(item.symbol)
            and metrics.low_5m > 0
            and metrics.swing_5m.is_finite()
            and metrics.coverage_ratio >= self._minimum_coverage_ratio
            and item.quote_volume_24h >= self._minimum_quote_volume_24h
            and metrics.quote_volume_5m >= self._minimum_quote_volume_5m
            and metrics.trade_count_5m >= self._minimum_trade_count_5m
        )
