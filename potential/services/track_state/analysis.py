"""compute_track_b -- pure event-sourcing function.

S2 stub: always EMPTY. S5 extends with analysis_active/closed states.
"""

from __future__ import annotations

from datetime import date

from potential.models.candidate_event import CandidateEvent
from potential.models.enums import TrackStateKind
from potential.models.track_state import AnalysisTrackState


def compute_track_b(
    events: list[CandidateEvent],
    *,
    now: date,  # noqa: ARG001 -- S5 uses this for overdue computation
) -> AnalysisTrackState:
    return AnalysisTrackState(kind=TrackStateKind.EMPTY)
