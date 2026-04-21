"""compute_track_c -- pure event-sourcing function.

S2 stub: always EMPTY. S6 extends with other_active/closed states.
"""

from __future__ import annotations

from datetime import date

from potential.models.candidate_event import CandidateEvent
from potential.models.enums import TrackStateKind
from potential.models.track_state import OtherTrackState


def compute_track_c(
    events: list[CandidateEvent],
    *,
    now: date,  # noqa: ARG001 -- S6 uses this for overdue computation
) -> OtherTrackState:
    return OtherTrackState(kind=TrackStateKind.EMPTY)
