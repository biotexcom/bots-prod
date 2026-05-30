"""Shared event fold — single source for the 7 common track states.

DRY (python-design-patterns rule-of-three): ListPageService, FilterCountsService,
and TraineeCardService all folded the same compute_* functions over the same
events. This module is that one source. The card service additionally folds the
per-stage states (analyses/treatment/doctor_1st/doctor_2nd) + finale preconditions
on top of these shared states.

Per python-design-patterns: start with a function, not a class. `FoldedStates`
is a frozen value record (not a service); the work is the pure `fold_card_states`
function.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from potential.models.candidate_event import CandidateEvent
from potential.models.enums import CardMode
from potential.models.track_state import (
    AnalysisTrackState,
    CokeState,
    DifTrackState,
    OtherTrackState,
    PeriodState,
)
from potential.services.track_state import (
    compute_card_mode,
    compute_coke,
    compute_finality,
    compute_period,
    compute_track_b,
    compute_track_c,
    compute_track_d,
)
from potential.services.track_state.finality import FinalState


@dataclass(frozen=True, slots=True)
class FoldedStates:
    """The 7 shared track states folded from one event list, once."""

    period: PeriodState
    coke: CokeState
    track_b: AnalysisTrackState
    track_c: OtherTrackState
    track_d: DifTrackState
    final: FinalState | None
    mode: CardMode


def fold_card_states(
    events: list[CandidateEvent],
    *,
    now: date,
    program_type: str | None,
) -> FoldedStates:
    """Fold the 7 shared track states. Identical to the prior inline folds.

    Order matters: `compute_card_mode` reads the four track states + finality.
    """
    period = compute_period(events, now=now)
    coke = compute_coke(events, now=now)
    track_b = compute_track_b(events, now=now, program_type=program_type)
    track_c = compute_track_c(events, now=now)
    track_d = compute_track_d(events)
    final = compute_finality(events)
    mode = compute_card_mode(events, (period, coke, track_b, track_c), final)
    return FoldedStates(
        period=period,
        coke=coke,
        track_b=track_b,
        track_c=track_c,
        track_d=track_d,
        final=final,
        mode=mode,
    )
