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

from dataclasses import dataclass
from datetime import date

from potential.models.analyses_state import AnalysesState
from potential.models.candidate_event import CandidateEvent
from potential.models.doctor_1st_state import Doctor1stState
from potential.models.doctor_2nd_state import Doctor2ndState
from potential.models.enums import CardMode
from potential.models.track_state import (
    CokeState,
    DifTrackState,
    OtherTrackState,
    PeriodState,
)
from potential.models.treatment_state import TreatmentState
from potential.services.track_state import (
    compute_card_mode,
    compute_coke,
    compute_finality,
    compute_period,
    compute_track_c,
    compute_track_d,
)
from potential.services.track_state.compute_analyses import compute_analyses
from potential.services.track_state.compute_doctor_1st import compute_doctor_1st
from potential.services.track_state.compute_doctor_2nd import compute_doctor_2nd
from potential.services.track_state.compute_treatment import compute_treatment
from potential.services.track_state.finality import FinalState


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
    program_type: str | None,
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
    doctor_2nd = compute_doctor_2nd(events, now=now, program_type=program_type)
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
