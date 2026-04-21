"""compute_card_mode -- which of the 5 main-card modes to render.

Architecture §5.2b. Called from render_main_card exactly once per render.
"""

from __future__ import annotations

from potential.models.candidate_event import CandidateEvent
from potential.models.enums import CardMode, EventType, FinalStatus, TrackStateKind
from potential.models.track_state import (
    AnalysisTrackState,
    OtherTrackState,
    PeriodTrackState,
)
from potential.services.track_state.finality import FinalState

type _Tracks = tuple[PeriodTrackState, AnalysisTrackState, OtherTrackState]


def compute_card_mode(
    events: list[CandidateEvent],
    tracks: _Tracks,
    final: FinalState | None,
) -> CardMode:
    """One source of truth for the 5-mode dispatcher (main-card.md)."""
    if final is not None and final.status == FinalStatus.JOINED:
        return CardMode.IN_PROGRAM
    # REJECTED/NOT_JOINED are *interim* -- contact stays in the list.
    if any(e.event_type == EventType.CONTACT_REJECTED for e in events):
        return CardMode.REJECTED
    if any(
        e.event_type == EventType.CONTACT_NOT_JOINED_PROGRAM for e in events
    ):
        return CardMode.NOT_JOINED
    if tracks[2].kind != TrackStateKind.EMPTY:
        return CardMode.OTHER_ACTIVE
    return CardMode.NORMAL
