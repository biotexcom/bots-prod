"""Shared event fold — single source for all folded track states.

DRY (python-design-patterns rule-of-three): ListPageService, FilterCountsService,
and TraineeCardService all folded the same compute_* functions over the same
events. This module is that one source: the 4 common tracks (period / coke /
track_c / track_d), the 4 per-stage Track B boxes
(analyses / doctor_1st / doctor_2nd / treatment), finality, and card mode. The
card service additionally computes finale preconditions on top of these states.

Per python-design-patterns: start with a function, not a class. `FoldedStates`
is a frozen value record (not a service); the work is the pure `fold_card_states`
function.
"""

from __future__ import annotations

import copy
from dataclasses import dataclass
from datetime import date

from apps.potential.models.analyses_state import AnalysesState
from apps.potential.models.candidate_event import CandidateEvent
from apps.potential.models.doctor_1st_state import Doctor1stState
from apps.potential.models.doctor_2nd_state import Doctor2ndState
from apps.potential.models.enums import CardMode, PriorityGroup
from apps.potential.models.list_page import CandidateRow, ContactRow
from apps.potential.models.track_state import (
    CokeState,
    DifTrackState,
    OtherTrackState,
    PeriodState,
)
from apps.potential.models.treatment_state import TreatmentState
from apps.potential.services.track_state import (
    compute_card_mode,
    compute_coke,
    compute_finality,
    compute_period,
    compute_track_c,
    compute_track_d,
)
from apps.potential.services.track_state.compute_analyses import compute_analyses
from apps.potential.services.track_state.compute_doctor_1st import compute_doctor_1st
from apps.potential.services.track_state.compute_doctor_2nd import compute_doctor_2nd
from apps.potential.services.track_state.compute_treatment import compute_treatment
from apps.potential.services.track_state.effective_program import (
    compute_effective_program,
)
from apps.potential.services.track_state.finality import FinalState
from apps.potential.services.track_state.fresh_cycle import compute_is_fresh_cycle
from apps.potential.services.track_state.priority import compute_priority_group
from apps.potential.services.track_state.sort_key import compute_sort_key


@dataclass(frozen=True, slots=True)
class FoldedStates:
    """The shared track states folded from one event list, once.

    Track B is the 4 per-stage boxes (analyses/doctor_1st/doctor_2nd/treatment)
    — list + card both read the SAME boxes (design §4, Level 1). The old
    monolithic Track B state is gone.
    """

    period: PeriodState
    coke: CokeState
    track_c: OtherTrackState
    track_d: DifTrackState
    final: FinalState | None
    mode: CardMode
    analyses: AnalysesState
    doctor_1st: Doctor1stState
    doctor_2nd: Doctor2ndState
    treatment: TreatmentState


def fold_card_states(
    events: list[CandidateEvent],
    *,
    now: date,
) -> FoldedStates:
    """Fold all track states: 4 common tracks + 4 per-stage Track B boxes.

    Order matters: `compute_card_mode` reads the four track states + finality.
    """
    period = compute_period(events, now=now)
    coke = compute_coke(events, now=now)
    track_c = compute_track_c(events, now=now)
    track_d = compute_track_d(events)
    final = compute_finality(events)
    mode = compute_card_mode(events, (period, coke, track_c), final)
    analyses = compute_analyses(events, now=now)
    doctor_1st = compute_doctor_1st(events, now=now)
    doctor_2nd = compute_doctor_2nd(events, now=now)
    treatment = compute_treatment(events, now=now)
    return FoldedStates(
        period=period,
        coke=coke,
        track_c=track_c,
        track_d=track_d,
        final=final,
        mode=mode,
        analyses=analyses,
        doctor_1st=doctor_1st,
        doctor_2nd=doctor_2nd,
        treatment=treatment,
    )


def build_candidate_row(
    contact: ContactRow, events: list[CandidateEvent], *, now: date
) -> CandidateRow:
    """Fold one contact into a fully-computed CandidateRow.

    Single source for list rows AND the obzvon gate. Order matters:
    compute_priority_group reads card_mode + tracks; compute_sort_key reads
    priority_group. Do NOT collapse into one CandidateRow(...) call (PM-S11-24).
    """
    f = fold_card_states(events, now=now)
    is_fresh = compute_is_fresh_cycle(events)
    base = CandidateRow(
        id=contact.id,
        name=contact.name,
        pipeline_added_at=contact.pipeline_added_at,
        period=f.period,
        coke=f.coke,
        track_c=f.track_c,
        final=f.final,
        card_mode=f.mode,
        priority_group=PriorityGroup.NEW,
        sort_key=(0, 0, 0.0, 0),
        track_d=f.track_d,
        is_fresh_cycle=is_fresh,
        analyses=f.analyses,
        doctor_1st=f.doctor_1st,
        doctor_2nd=f.doctor_2nd,
        treatment=f.treatment,
        effective_program=compute_effective_program(contact.program_type, events),
    )
    group = compute_priority_group(base)
    with_group = copy.replace(base, priority_group=group)
    sk = compute_sort_key(with_group, now)
    return copy.replace(with_group, sort_key=sk)
