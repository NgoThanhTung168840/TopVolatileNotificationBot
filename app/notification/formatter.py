"""Compact, HTML-safe Telegram report formatter."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal
from html import escape
from zoneinfo import ZoneInfo

TELEGRAM_TEXT_LIMIT = 4096


@dataclass(frozen=True, slots=True)
class ReportCandidate:
    symbol: str
    status: str
    swing_5m: Decimal
    swing_1m: Decimal | None
    return_5m: Decimal
    range_position: Decimal | None
    quote_volume_5m: Decimal
    trade_count_5m: int
    spread_percent: Decimal | None
    coverage_ratio: Decimal
    close_price: Decimal


def format_volume(value: Decimal) -> str:
    """Render quote volume with a stable K/M/B suffix."""
    absolute = abs(value)
    for threshold, suffix in (
        (Decimal("1000000000"), "B"),
        (Decimal("1000000"), "M"),
        (Decimal("1000"), "K"),
    ):
        if absolute >= threshold:
            return f"{value / threshold:.1f}".rstrip("0").rstrip(".") + suffix
    return f"{value:.0f}"


def format_price(value: Decimal) -> str:
    """Keep small positive prices visible while avoiding noisy trailing zeroes."""
    if value == 0:
        return "0"
    if abs(value) < Decimal("0.01"):
        places = min(16, max(8, -value.copy_abs().adjusted()))
    else:
        places = 6 if abs(value) < 1 else 4
    rendered = f"{value:.{places}f}".rstrip("0").rstrip(".")
    return rendered if rendered not in {"", "-0"} else format(value, "f")


def format_report(
    candidates: list[ReportCandidate] | tuple[ReportCandidate, ...],
    *,
    window_start_ms: int,
    window_end_ms: int,
    scanned_count: int,
    eligible_count: int,
    timezone: str = "Asia/Bangkok",
    limit: int = TELEGRAM_TEXT_LIMIT,
) -> str:
    """Build one report, dropping secondary fields before candidates if needed."""
    if limit < 1 or limit > TELEGRAM_TEXT_LIMIT:
        raise ValueError("limit must be between 1 and 4096")
    zone = UTC if timezone == "UTC" else ZoneInfo(timezone)
    start = datetime.fromtimestamp(window_start_ms / 1000, zone).strftime("%H:%M:%S")
    end = datetime.fromtimestamp(window_end_ms / 1000, zone).strftime("%H:%M:%S")
    safe_zone = escape(timezone)
    header = [
        "<b>🔥 TOP 5 ỨNG VIÊN BINANCE SPOT</b>",
        f"⏱ {start}-{end} | {safe_zone}",
        f"📊 Đã quét: {scanned_count} | Hợp lệ: {eligible_count}",
        f"Ứng viên thực tế: {len(candidates)}",
    ]
    footer = "<i>Thống kê biến động, không phải tín hiệu mua bán.</i>"
    detailed = [
        _candidate_lines(item, rank, compact=False) for rank, item in enumerate(candidates, 1)
    ]
    text = _join_report(header, detailed, footer)
    if len(text) <= limit:
        return text

    compact = [
        _candidate_lines(item, rank, compact=True) for rank, item in enumerate(candidates, 1)
    ]
    text = _join_report(header, compact, footer)
    if len(text) <= limit:
        return text

    while compact and len(text) > limit:
        compact.pop()
        text = _join_report(header, compact, footer)
    if len(text) > limit:
        text = text[:limit]
    return text


def _candidate_lines(candidate: ReportCandidate, rank: int, *, compact: bool) -> str:
    symbol = escape(candidate.symbol)
    status = escape(candidate.status)
    first = (
        f"<b>{rank}. {symbol}</b> | {status}\n"
        f"Swing 5m: {candidate.swing_5m:.2f}% | 1m: {_percent(candidate.swing_1m)} | "
        f"Return: {candidate.return_5m:+.2f}%"
    )
    if compact:
        return (
            first + f"\nGiá: {format_price(candidate.close_price)} | "
            f"Vol: {format_volume(candidate.quote_volume_5m)}"
        )
    return (
        first + f"\nVị trí: {_percent(candidate.range_position)} | Vol 5m: "
        f"{format_volume(candidate.quote_volume_5m)} | Trades: {candidate.trade_count_5m:,}"
        + f"\nSpread: {_percent(candidate.spread_percent)} | "
        f"Coverage: {candidate.coverage_ratio * 100:.1f}% | "
        f"Giá: {format_price(candidate.close_price)}"
    )


def _percent(value: Decimal | None) -> str:
    return "N/A" if value is None else f"{value:.2f}%"


def _join_report(header: list[str], candidates: list[str], footer: str) -> str:
    return "\n".join([*header, "", *candidates, "", footer])
