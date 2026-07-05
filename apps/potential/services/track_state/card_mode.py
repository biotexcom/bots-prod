"""compute_card_mode -- which of the 4 main-card modes to render.

Architecture §5.2b. Called from render_main_card exactly once per render.
"""

from __future__ import annotations

from apps.potential.common.constants import SURROGATE_AGE_MAX_INCLUSIVE
from apps.potential.models.candidate_event import CandidateEvent
from apps.potential.models.enums import CardMode, EventType, FinalStatus, TrackStateKind
from apps.potential.models.track_state import (
    CokeState,
    OtherTrackState,
    PeriodState,
)
from apps.potential.services.track_state.finality import FinalState

type _Tracks = tuple[PeriodState, CokeState, OtherTrackState]


def compute_card_mode(
    events: list[CandidateEvent],
    tracks: _Tracks,
    final: FinalState | None,
    *,
    age: int | None = None,
) -> CardMode:
    """One source of truth for the mode dispatcher (main-card.md).

    Order: IN_PROGRAM → REJECTED → AGE_STOP → OTHER_ACTIVE → NORMAL.
    `age` is the display-age (C10, owner re-check): the CARD service supplies
    it; the LIST path (ContactRow — no DOB) leaves None, so AGE_STOP is a
    card-only mode (§D-4.13) and existing 3-arg calls stay valid.
    """
    if final is not None and final.status == FinalStatus.JOINED:
        return CardMode.IN_PROGRAM
    if any(e.event_type == EventType.CONTACT_REJECTED for e in events):
        return CardMode.REJECTED
    if age is not None and age > SURROGATE_AGE_MAX_INCLUSIVE:
        # §D-5.11: REJECTED precedence above prevents mode flapping.
        return CardMode.AGE_STOP
    if tracks[2].kind == TrackStateKind.OTHER_ACTIVE:
        return CardMode.OTHER_ACTIVE
    return CardMode.NORMAL
