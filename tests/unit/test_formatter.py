from __future__ import annotations

from decimal import Decimal

from app.notification.formatter import ReportCandidate, format_price, format_report, format_volume


def candidate(symbol: str = "BTCUSDT") -> ReportCandidate:
    return ReportCandidate(
        symbol=symbol,
        status="NEW",
        swing_5m=Decimal("2.841"),
        swing_1m=Decimal("0.91"),
        return_5m=Decimal("0.72"),
        range_position=Decimal("58"),
        quote_volume_5m=Decimal("12800000"),
        trade_count_5m=8421,
        spread_percent=Decimal("0.012"),
        coverage_ratio=Decimal("1"),
        close_price=Decimal("0.0000000012"),
    )


def test_escapes_dynamic_html_and_contains_all_required_fields() -> None:
    text = format_report(
        [candidate("A&B<USDT>")],
        window_start_ms=0,
        window_end_ms=300_000,
        scanned_count=186,
        eligible_count=142,
        timezone="UTC",
    )
    assert "A&amp;B&lt;USDT&gt;" in text
    assert "Swing 5m:" in text
    assert "Return:" in text
    assert "Spread:" in text
    assert "Coverage:" in text
    assert "Đã quét: 186 | Hợp lệ: 142" in text


def test_less_than_five_candidates_is_explicit() -> None:
    text = format_report(
        [candidate()],
        window_start_ms=0,
        window_end_ms=300_000,
        scanned_count=1,
        eligible_count=1,
        timezone="UTC",
    )
    assert "Ứng viên thực tế: 1" in text


def test_report_never_exceeds_telegram_limit() -> None:
    candidates = [candidate(f"COIN{'X' * 3000}{index}") for index in range(5)]
    text = format_report(
        candidates,
        window_start_ms=0,
        window_end_ms=300_000,
        scanned_count=5,
        eligible_count=5,
        timezone="UTC",
    )
    assert len(text) <= 4096
    assert text.endswith("</i>")


def test_volume_suffixes_and_small_price() -> None:
    assert format_volume(Decimal("1200")) == "1.2K"
    assert format_volume(Decimal("1200000")) == "1.2M"
    assert format_volume(Decimal("1200000000")) == "1.2B"
    assert format_price(Decimal("0.0000000012")) != "0"
