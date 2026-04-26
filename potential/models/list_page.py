"""List page models -- row + page container."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from potential.models.enums import CardMode, FilterCategory
from potential.models.track_state import (
    AnalysisTrackState,
    OtherTrackState,
    PeriodTrackState,
)
from potential.services.track_state.finality import FinalState


@dataclass(frozen=True, slots=True)
class ContactRow:
    """Raw contact data from SQL, before state computation."""

    id: int
    name: str | None
    pipeline_added_at: datetime


@dataclass(frozen=True, slots=True)
class CandidateRow:
    """Fully computed row for list rendering."""

    id: int
    name: str | None
    track_a: PeriodTrackState
    track_b: AnalysisTrackState
    track_c: OtherTrackState
    final: FinalState | None
    card_mode: CardMode


@dataclass(frozen=True, slots=True)
class ListPageData:
    rows: tuple[CandidateRow, ...]
    page: int  # 1-based for display
    total_pages: int  # >= 0; 0 when list is empty
    total: int  # matched-after-filter count (== total_unfiltered if no filter)
    filter: FilterCategory | None
    counts: dict[FilterCategory, int]
    # Total active contacts BEFORE filter is applied (for "5/47" header).
    # Populated only when `filter is not None`; defaults to 0 to keep the
    # S2 contract for callers that haven't been migrated. PM-S7-11.
    total_unfiltered: int = 0
