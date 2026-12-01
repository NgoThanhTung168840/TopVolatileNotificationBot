from decimal import Decimal

from app.market.candidate_history import CandidateHistory, CandidateStatus
from app.market.metrics import WindowMetrics
from app.market.selector import RankedCandidate


def candidate(symbol: str, rank: int) -> RankedCandidate:
    metrics = WindowMetrics(
        window_start_ms=0,
        window_end_ms=300_000,
        open_5m=Decimal("1"),
        high_5m=Decimal("2"),
        low_5m=Decimal("1"),
        close_5m=Decimal("1"),
        swing_1m=None,
        swing_5m=Decimal("100"),
        return_5m=Decimal("0"),
        range_position=None,
        quote_volume_5m=Decimal("100"),
        trade_count_5m=10,
        coverage_ratio=Decimal("1"),
        bucket_count=300,
        expected_bucket_count=300,
    )
    return RankedCandidate(
        symbol=symbol,
        rank=rank,
        metrics=metrics,
        quote_volume_24h=Decimal("10000000"),
        bid_price=Decimal("1"),
        ask_price=Decimal("1"),
        spread_percent=Decimal("0"),
    )


def test_first_report_marks_all_candidates_new() -> None:
    entries = CandidateHistory().update((candidate("A", 1), candidate("B", 2)))

    assert [entry.status for entry in entries] == [CandidateStatus.NEW, CandidateStatus.NEW]
    assert [entry.consecutive_reports for entry in entries] == [1, 1]


def test_next_report_tracks_rank_movements_and_streaks() -> None:
    history = CandidateHistory()
    history.update((candidate("A", 1), candidate("B", 2), candidate("C", 3)))

    entries = history.update((candidate("B", 1), candidate("A", 2), candidate("C", 3)))

    assert [entry.status for entry in entries] == [
        CandidateStatus.RISING,
        CandidateStatus.FALLING,
        CandidateStatus.CONTINUING,
    ]
    assert [entry.consecutive_reports for entry in entries] == [2, 2, 2]


def test_reentry_after_absence_is_new() -> None:
    history = CandidateHistory()
    history.update((candidate("A", 1),))
    history.update(())

    entry = history.update((candidate("A", 1),))[0]

    assert entry.status is CandidateStatus.NEW
    assert entry.consecutive_reports == 1
