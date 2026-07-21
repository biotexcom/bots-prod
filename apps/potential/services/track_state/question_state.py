"""compute_question_state — the ONE doctor-question read-model (f9 §4.11).

Every pre-entry consequence — the card/list/idle line, the one-open-question
belt, the cancel belt, the program gates and the manager-brain STATE line —
reads THIS fold. A second derivation of «is a question open» or «is surrogate
closed pre-entry» is a defect (design §5.3): feeding consumers separately is
how a red button and a permissive tool drift apart.

Anchor: the LATEST `DOCTOR_MESSAGE` (direction=manager) whose payload carries a
`question` key. It stays OPEN until a later event names its id in
`question_event_id` — a `PRE_ENTRY_DECISION` / `REPEAT_ENTRY_DECISION` closes it
with the ruling, a `DOCTOR_QUESTION_CANCELLED` withdraws it (the line
disappears; HISTORY keeps the reason).

The two closure flags are CHRONOLOGICAL per program family and independent of
the current question: a pre-entry deny closes its family until a later allow or
a REAL doctor verdict for that duty supersedes it (§4.7).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from enum import StrEnum
from typing import TYPE_CHECKING, Any

from apps.potential.models.enums import EventType
from libs.core.timezone import TASHKENT

if TYPE_CHECKING:
    from apps.potential.models.candidate_event import CandidateEvent

# Which program families a ruling on `program` closes or reopens.
_SURROGATE_PROGRAMS = frozenset({"surrogate", "surrogate_donor"})
_DONOR_PROGRAMS = frozenset({"donor", "surrogate_donor"})
# A REAL verdict for this duty supersedes the provisional pre-entry ruling.
_SURROGATE_DUTY = "surrogate_verdict"
_DONOR_DUTY = "donor_verdict"
# The ruling answers that DENY; everything else (`yes`, `when`) allows.
_DENY_ANSWER = "no"
_RULING_TYPES = frozenset(
    {EventType.PRE_ENTRY_DECISION, EventType.REPEAT_ENTRY_DECISION}
)
_CANCELLED = EventType.DOCTOR_QUESTION_CANCELLED


class QuestionStateKind(StrEnum):
    """Where the girl's latest doctor question stands."""

    NONE = "none"
    OPEN = "open"
    ALLOWED = "allowed"
    DENIED = "denied"


@dataclass(frozen=True, slots=True)
class QuestionState:
    """The folded question picture — the ONE source (§4.11)."""

    kind: QuestionStateKind = QuestionStateKind.NONE
    ask_date: date | None = None
    close_date: date | None = None
    ask_event_id: int = 0
    program: str | None = None  # LabLinkProgram value of the ASKED program
    question_ru: str = ""
    question_uz: str = ""
    answer_ru: str = ""
    answer_uz: str = ""
    clinician_kind: str | None = None  # ClinicianKind value
    surrogate_denied_pre_entry: bool = False
    donor_denied_pre_entry: bool = False


def _business_date(ev: CandidateEvent) -> date:
    """The manager-facing day — Tashkent, never the server's UTC day."""
    return ev.created_at.astimezone(TASHKENT).date()


def _is_question(ev: CandidateEvent) -> bool:
    return (
        ev.event_type is EventType.DOCTOR_MESSAGE
        and ev.payload.get("direction") == "manager"
        and isinstance(ev.payload.get("question"), dict)
    )


def _closure_flags(events: list[CandidateEvent]) -> tuple[bool, bool]:
    """(surrogate_denied, donor_denied) walked in event order (§4.7)."""
    surrogate = donor = False
    for ev in sorted(events, key=lambda e: e.id):
        if ev.event_type is EventType.PRE_ENTRY_DECISION:
            program = str(ev.payload.get("program") or "")
            denied = ev.payload.get("answer") == _DENY_ANSWER
            if program in _SURROGATE_PROGRAMS:
                surrogate = denied
            if program in _DONOR_PROGRAMS:
                donor = denied
        elif ev.event_type is EventType.DOCTOR_VERDICT:
            duty = ev.payload.get("duty")
            if duty == _SURROGATE_DUTY:
                surrogate = False
            elif duty == _DONOR_DUTY:
                donor = False
    return surrogate, donor


def compute_question_state(events: list[CandidateEvent]) -> QuestionState:
    """Fold the girl's latest doctor question and its ruling (§4.11)."""
    surrogate_denied, donor_denied = _closure_flags(events)
    ordered = sorted(events, key=lambda e: e.id)
    anchor = next((ev for ev in reversed(ordered) if _is_question(ev)), None)
    if anchor is None:
        return QuestionState(
            surrogate_denied_pre_entry=surrogate_denied,
            donor_denied_pre_entry=donor_denied,
        )

    question: dict[str, Any] = anchor.payload["question"]
    base = QuestionState(
        kind=QuestionStateKind.OPEN,
        ask_date=_business_date(anchor),
        ask_event_id=anchor.id,
        program=question.get("program"),
        question_ru=str(anchor.payload.get("text_ru") or ""),
        question_uz=str(anchor.payload.get("text_uz") or ""),
        surrogate_denied_pre_entry=surrogate_denied,
        donor_denied_pre_entry=donor_denied,
    )

    answering = [
        ev
        for ev in ordered
        if ev.id > anchor.id
        and ev.payload.get("question_event_id") == anchor.id
        and (ev.event_type in _RULING_TYPES or ev.event_type is _CANCELLED)
    ]
    if not answering:
        return base

    latest = answering[-1]
    if latest.event_type is _CANCELLED:
        # Withdrawn before an answer — the line disappears from every surface.
        return QuestionState(
            surrogate_denied_pre_entry=surrogate_denied,
            donor_denied_pre_entry=donor_denied,
        )
    denied = latest.payload.get("answer") == _DENY_ANSWER
    return QuestionState(
        kind=QuestionStateKind.DENIED if denied else QuestionStateKind.ALLOWED,
        ask_date=base.ask_date,
        close_date=_business_date(latest),
        ask_event_id=anchor.id,
        program=base.program,
        question_ru=base.question_ru,
        question_uz=base.question_uz,
        answer_ru=str(latest.payload.get("full_ru") or ""),
        answer_uz=str(latest.payload.get("full_uz") or ""),
        clinician_kind=latest.payload.get("clinician_kind"),
        surrogate_denied_pre_entry=surrogate_denied,
        donor_denied_pre_entry=donor_denied,
    )
