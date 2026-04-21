"""List page models — row + page container."""

from dataclasses import dataclass

from selection.models.enums import FilterCategory, FinalStatus
from selection.models.track_state import (
    AnalysisTrackState,
    OtherTrackState,
    PeriodTrackState,
)


@dataclass(frozen=True, slots=True)
class CandidateRow:
    id: int
    name: str
    track_a: PeriodTrackState
    track_b: AnalysisTrackState
    track_c: OtherTrackState
    final_status: FinalStatus | None


@dataclass(frozen=True, slots=True)
class ListPageData:
    rows: tuple[CandidateRow, ...]
    page: int
    total_pages: int
    total: int
    filter: FilterCategory | None
    counts: dict[FilterCategory, int]
