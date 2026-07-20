"""List page models -- row + page container."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime

from apps.potential.models.analyses_state import AnalysesState
from apps.potential.models.doctor_1st_state import Doctor1stState
from apps.potential.models.doctor_2nd_state import Doctor2ndState
from apps.potential.models.enums import (
    CardMode,
    FilterCategory,
    PriorityGroup,
    SubFilterKind,
)
from apps.potential.models.track_state import (
    CokeState,
    DifTrackState,
    OtherTrackState,
    PeriodState,
)
from apps.potential.models.treatment_state import TreatmentState
from apps.potential.services.track_state.finality import FinalState
from apps.potential.services.track_state.question_state import QuestionState
from apps.potential.services.track_state.verdict_plan import VerdictPlanState


@dataclass(frozen=True, slots=True)
class ContactRow:
    """Raw contact data from SQL, before state computation."""

    id: int
    name: str | None
    pipeline_added_at: datetime
    program_type: str | None = None


@dataclass(frozen=True, slots=True)
class CandidateRow:
    """Fully computed row for list rendering.

    Phase S11: `priority_group` + `sort_key` precomputed in
    `_build_candidate_row` so renderers / sorters never recompute (PM-S11-10).
    `pipeline_added_at` lifted from `ContactRow` so `compute_sort_key` has the
    timestamp tie-breaker without a separate fetch.
    """

    id: int
    name: str | None
    pipeline_added_at: datetime
    period: PeriodState
    coke: CokeState
    track_c: OtherTrackState
    final: FinalState | None
    card_mode: CardMode
    priority_group: PriorityGroup
    sort_key: tuple[int, int, float, int]
    track_d: DifTrackState = field(default_factory=DifTrackState)
    is_fresh_cycle: bool = False
    # B8: program icon prefix — the effective program collapsed with the
    # donor-verdict chain (same semantics as the card 🎯 line, which renders
    # text labels; the icons match the program-choice buttons). None → no icon.
    effective_program: str | None = None
    # The 4 per-stage track-B boxes — list reads the SAME boxes the card does
    # (design §4, Level 1). default_factory so legacy test constructors that
    # omit them still build an EMPTY-stage row.
    analyses: AnalysesState = field(default_factory=AnalysesState)
    doctor_1st: Doctor1stState = field(default_factory=Doctor1stState)
    doctor_2nd: Doctor2ndState = field(default_factory=Doctor2ndState)
    treatment: TreatmentState = field(default_factory=TreatmentState)
    # 1d §D-4.8: unread lab messages (💬 suffix on the list row) — fold-derived.
    unseen_lab_msgs: int = 0
    unseen_doctor_msgs: int = 0  # f7 §4.10 — the doctor-section sibling
    # ф6 §4.1: the live doctor-plan hint under the main line — fold-derived.
    verdict_plan: VerdictPlanState = field(default_factory=VerdictPlanState)
    # f9 §4.11: the open-question line the row carries — fold-derived.
    question: QuestionState = field(default_factory=QuestionState)


@dataclass(frozen=True, slots=True)
class ListPageData:
    rows: tuple[CandidateRow, ...]
    page: int  # 1-based for display
    total_pages: int  # >= 0; 0 when list is empty
    total: int  # matched-after-filter count (== count_active when filter is None)
    filter: FilterCategory | None
    counts: dict[FilterCategory, int]
    # Active contacts BEFORE the filter narrows the set. None when `filter`
    # is None (no header "M/N" shown). Distinct sentinel — not 0 — so a
    # consumer never confuses "no filter active" with "filter narrowed to 0".
    total_unfiltered: int | None = None
    # Phase S11 (PM-S11-3, spec §6.3) — neighbour rows let the renderer
    # decorate ◀ / ▶ pagination buttons with the priority-group icon of
    # the adjacent page's boundary card. None at the ends of the list.
    prev_neighbour_row: CandidateRow | None = None
    next_neighbour_row: CandidateRow | None = None
    search_query: str | None = None
    sub_filter: SubFilterKind | None = None
    sub_counts: dict[SubFilterKind, int] | None = None
