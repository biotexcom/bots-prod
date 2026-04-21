"""compute_track_a -- pure event-sourcing function.

S2 stub: always EMPTY. S4 extends with waiting_period/coke_active/coke_closed states.
"""

from __future__ import annotations

from datetime import date

from potential.models.candidate_event import CandidateEvent
from potential.models.enums import TrackStateKind
from potential.models.track_state import PeriodTrackState


def compute_track_a(
    events: list[CandidateEvent],
    *,
    now: date,  # noqa: ARG001 -- S4 uses this for overdue computation
) -> PeriodTrackState:
    return PeriodTrackState(kind=TrackStateKind.EMPTY)
