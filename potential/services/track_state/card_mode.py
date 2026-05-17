"""compute_card_mode -- which of the 4 main-card modes to render.

Architecture §5.2b. Called from render_main_card exactly once per render.
"""

from __future__ import annotations

from potential.models.candidate_event import CandidateEvent
from potential.models.enums import CardMode, EventType, FinalStatus, TrackStateKind
from potential.models.track_state import (
    AnalysisTrackState,
    CokeState,
    OtherTrackState,
    PeriodState,
)
from potential.services.track_state.finality import FinalState

type _Tracks = tuple[PeriodState, CokeState, AnalysisTrackState, OtherTrackState]


def compute_card_mode(
    events: list[CandidateEvent],
    tracks: _Tracks,
    final: FinalState | None,
) -> CardMode:
    """One source of truth for the 4-mode dispatcher (main-card.md)."""
    if final is not None and final.status == FinalStatus.JOINED:
        return CardMode.IN_PROGRAM
    if any(e.event_type == EventType.CONTACT_REJECTED for e in events):
        return CardMode.REJECTED
    if tracks[3].kind == TrackStateKind.OTHER_ACTIVE:
        return CardMode.OTHER_ACTIVE
    return CardMode.NORMAL
