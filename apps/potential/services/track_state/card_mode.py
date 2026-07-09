"""compute_card_mode -- which of the 4 main-card modes to render.

Architecture §5.2b. Called from render_main_card exactly once per render.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from apps.potential.models.candidate_event import CandidateEvent
from apps.potential.models.enums import CardMode, EventType, FinalStatus, TrackStateKind
from apps.potential.models.track_state import (
    CokeState,
    OtherTrackState,
    PeriodState,
)
from apps.potential.services.track_state.finality import FinalState

if TYPE_CHECKING:
    from apps.potential.services.program_age_block import ProgramAgeBlock

type _Tracks = tuple[PeriodState, CokeState, OtherTrackState]


def compute_card_mode(
    events: list[CandidateEvent],
    tracks: _Tracks,
    final: FinalState | None,
    *,
    block: ProgramAgeBlock | None = None,
) -> CardMode:
    """One source of truth for the mode dispatcher (main-card.md).

    Order: IN_PROGRAM → REJECTED → AGE_STOP → OTHER_ACTIVE → NORMAL.
    `block` (fix-3 §4.5B) is supplied only by the CARD service; AGE_STOP fires
    on a PASSPORT age > 40 (`full_stop`) — a two-tier rule: anketa-only >40
    stays NORMAL with a warning line. The LIST path (ContactRow — no DOB)
    leaves it None, so AGE_STOP is a card-only mode (§D-4.13) and existing
    3-arg calls stay valid.
    """
    if final is not None and final.status == FinalStatus.JOINED:
        return CardMode.IN_PROGRAM
    if any(e.event_type == EventType.CONTACT_REJECTED for e in events):
        return CardMode.REJECTED
    if block is not None and block.full_stop:
        # §D-5.11: REJECTED precedence above prevents mode flapping.
        return CardMode.AGE_STOP
    if tracks[2].kind == TrackStateKind.OTHER_ACTIVE:
        return CardMode.OTHER_ACTIVE
    return CardMode.NORMAL
