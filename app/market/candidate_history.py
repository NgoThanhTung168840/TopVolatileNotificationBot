"""In-memory status tracking between consecutive candidate reports."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from app.market.selector import RankedCandidate


class CandidateStatus(StrEnum):
    NEW = "NEW"
    CONTINUING = "CONTINUING"
    RISING = "RISING"
    FALLING = "FALLING"


@dataclass(frozen=True, slots=True)
class CandidateReportEntry:
    candidate: RankedCandidate
    status: CandidateStatus
    consecutive_reports: int


class CandidateHistory:
    """Compare only with the last successful report; no persistence or I/O."""

    def __init__(self) -> None:
        self._previous_ranks: dict[str, int] = {}
        self._streaks: dict[str, int] = {}

    def update(self, candidates: tuple[RankedCandidate, ...]) -> tuple[CandidateReportEntry, ...]:
        entries = self.preview(candidates)
        self.commit(entries)
        return entries

    def preview(self, candidates: tuple[RankedCandidate, ...]) -> tuple[CandidateReportEntry, ...]:
        """Classify a report without advancing history before delivery succeeds."""
        entries: list[CandidateReportEntry] = []
        for candidate in candidates:
            previous_rank = self._previous_ranks.get(candidate.symbol)
            if previous_rank is None:
                status = CandidateStatus.NEW
                streak = 1
            else:
                status = _movement(previous_rank, candidate.rank)
                streak = self._streaks.get(candidate.symbol, 0) + 1
            entries.append(CandidateReportEntry(candidate, status, streak))
        return tuple(entries)

    def commit(self, entries: tuple[CandidateReportEntry, ...]) -> None:
        """Advance in-memory state after the corresponding report is accepted."""
        self._previous_ranks = {entry.candidate.symbol: entry.candidate.rank for entry in entries}
        self._streaks = {entry.candidate.symbol: entry.consecutive_reports for entry in entries}


def _movement(previous_rank: int, current_rank: int) -> CandidateStatus:
    if current_rank < previous_rank:
        return CandidateStatus.RISING
    if current_rank > previous_rank:
        return CandidateStatus.FALLING
    return CandidateStatus.CONTINUING
