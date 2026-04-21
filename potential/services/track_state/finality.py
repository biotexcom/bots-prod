"""Finality -- pure function: any finalization event ends the pipeline lifecycle.

Architecture §5.2a. S2 implementation is final -- S4-S6 only *write* the
finalization events, never change how they are read.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from potential.models.candidate_event import CandidateEvent
from potential.models.enums import EventType, FinalStatus

_FINALIZATION_MAP: dict[EventType, FinalStatus] = {
    EventType.CONTACT_JOINED_PROGRAM: FinalStatus.JOINED,
    EventType.CONTACT_ARCHIVED: FinalStatus.ARCHIVED,
    EventType.CONTACT_RETURNED_TO_QUEUE: FinalStatus.RETURNED_TO_QUEUE,
}


@dataclass(frozen=True, slots=True)
class FinalState:
    status: FinalStatus
    at: date
    reason: str | None = None


def compute_finality(events: list[CandidateEvent]) -> FinalState | None:
    """Return the most recent finalization event, or None if still active."""
    for ev in reversed(events):
        status = _FINALIZATION_MAP.get(ev.event_type)
        if status is None:
            continue
        return FinalState(
            status=status,
            at=ev.created_at.date(),
            # ru is the canonical key; render layer picks language.
            reason=ev.payload.get("reason_ru") or ev.payload.get("reason"),
        )
    return None
