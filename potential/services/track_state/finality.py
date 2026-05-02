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
    # REJECTED and NOT_JOINED are interim-final per main-card.md (Mode 3 / 5):
    # contact stays in the list with limited buttons. Surfacing them here lets
    # renderers and archive_flow read the bilingual reason from the same shape.
    EventType.CONTACT_REJECTED: FinalStatus.REJECTED,
    EventType.CONTACT_NOT_JOINED_PROGRAM: FinalStatus.NOT_JOINED,
}


@dataclass(frozen=True, slots=True)
class FinalState:
    status: FinalStatus
    at: date
    reason_ru: str | None = None
    reason_uz: str | None = None
    # S13 sub-scope A: bilingual full-text body for the expandable accordion
    # below the mode banner (REJECTED / NOT_JOINED / OTHER_ACTIVE).
    full_ru: str = ""
    full_uz: str = ""

    @property
    def reason(self) -> str | None:
        """Backward-compat: render layer picks via _lang_var; this returns ru."""
        return self.reason_ru


def compute_finality(events: list[CandidateEvent]) -> FinalState | None:
    """Return the most recent finalization event, or None if still active."""
    for ev in reversed(events):
        status = _FINALIZATION_MAP.get(ev.event_type)
        if status is None:
            continue
        # Bilingual reason: prefer typed _ru/_uz fields written by services
        # since S5; legacy events (pre-S5) used a single `reason` field.
        legacy_reason = ev.payload.get("reason")
        # S13: prefer canonical `short_*` (S12+) over legacy `reason_*` for the
        # banner short text; `full_*` powers the expandable accordion.
        short_ru = (
            ev.payload.get("short_ru")
            or ev.payload.get("reason_ru")
            or legacy_reason
        )
        short_uz = (
            ev.payload.get("short_uz")
            or ev.payload.get("reason_uz")
            or legacy_reason
        )
        return FinalState(
            status=status,
            at=ev.created_at.date(),
            reason_ru=short_ru,
            reason_uz=short_uz,
            full_ru=str(ev.payload.get("full_ru", "")),
            full_uz=str(ev.payload.get("full_uz", "")),
        )
    return None
