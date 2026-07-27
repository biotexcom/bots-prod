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

from collections.abc import Mapping
from dataclasses import dataclass, field, replace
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


class QuestionPerformer(StrEnum):
    """WHO was asked. A question belongs to a performer, never to «the girl» —
    a scout ask to the donor doctor while doctor-1 reviews is two live
    questions, and one global anchor made the newer erase the older (case-3)."""

    DOCTOR_1ST = "doctor_1st"
    DOCTOR_2ND = "doctor_2nd"
    LAB = "lab"


class QuestionHistory(StrEnum):
    """Which of the owner's two histories this question is living (2026-07-27).

    «вопрос во время действия держит его открытым; вопрос после закрытия —
    новое действие, которое перезаписывает»."""

    DURING_OPEN_ACTION = "during_open_action"  # История А — keeps the action open
    AFTER_CLOSE = "after_close"  # История Б — a new action, rewrites the line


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
    # fix-5 (F2-68 + owner 2026-07-27) — additive, so every shipped consumer
    # keeps reading the fields it already knows.
    performer: QuestionPerformer | None = None
    history: QuestionHistory | None = None
    # True → the question rides its HOST line's accordion instead of owning a
    # line: История А while the performer's action is still open. It flips to
    # False the moment the verdict lands with the answer still owed, because
    # then the question is the only thing left undone.
    host_active: bool = False
    by_performer: Mapping[QuestionPerformer, QuestionState] = field(
        default_factory=dict, repr=False, compare=False
    )

    def for_performer(self, performer: QuestionPerformer) -> QuestionState:
        """This performer's latest question, or an empty state when he has none."""
        return self.by_performer.get(performer, QuestionState())


def _performer_of(question: dict[str, Any]) -> QuestionPerformer:
    """Donor-family asks belong to the SECOND doctor; everything else to the
    first. The lab performer arrives with the lab question (T12)."""
    program = str(question.get("program") or "")
    if program in _DONOR_PROGRAMS and program not in _SURROGATE_PROGRAMS:
        return QuestionPerformer.DOCTOR_2ND
    return QuestionPerformer.DOCTOR_1ST


_DUTY_PERFORMER = {
    _SURROGATE_DUTY: QuestionPerformer.DOCTOR_1ST,
    _DONOR_DUTY: QuestionPerformer.DOCTOR_2ND,
}


def _open_actions_at(
    ordered: list[CandidateEvent], upto_id: int
) -> set[QuestionPerformer]:
    """Which performers had an OPEN action just before `upto_id`.

    A dispatch opens the performer's action, his verdict closes it — the same
    pairing the doctor folds use, read here only to tell История А from Б."""
    open_now: set[QuestionPerformer] = set()
    for ev in ordered:
        if ev.id >= upto_id:
            break
        duty = str(ev.payload.get("duty") or "")
        performer = _DUTY_PERFORMER.get(duty)
        if performer is None:
            continue
        if ev.event_type is EventType.SENT_TO_DOCTOR:
            open_now.add(performer)
        elif ev.event_type is EventType.DOCTOR_VERDICT:
            open_now.discard(performer)
    return open_now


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


def _fold_one(
    anchor: CandidateEvent,
    ordered: list[CandidateEvent],
    *,
    surrogate_denied: bool,
    donor_denied: bool,
) -> QuestionState:
    """One performer's latest question + its ruling (the shipped §4.11 logic)."""
    question: dict[str, Any] = anchor.payload["question"]
    performer = _performer_of(question)
    was_open = performer in _open_actions_at(ordered, anchor.id)
    still_open = performer in _open_actions_at(ordered, ordered[-1].id + 1)
    history = (
        QuestionHistory.DURING_OPEN_ACTION if was_open else QuestionHistory.AFTER_CLOSE
    )
    base = QuestionState(
        kind=QuestionStateKind.OPEN,
        ask_date=_business_date(anchor),
        ask_event_id=anchor.id,
        program=question.get("program"),
        question_ru=str(anchor.payload.get("text_ru") or ""),
        question_uz=str(anchor.payload.get("text_uz") or ""),
        surrogate_denied_pre_entry=surrogate_denied,
        donor_denied_pre_entry=donor_denied,
        performer=performer,
        history=history,
        # История А rides the host line ONLY while that action is still open;
        # once the verdict lands with the answer owed, the question owns the line.
        host_active=history is QuestionHistory.DURING_OPEN_ACTION and still_open,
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
        performer=performer,
        history=history,
        host_active=False,  # answered: it closes into its host's line
    )


def compute_question_state(events: list[CandidateEvent]) -> QuestionState:
    """Fold the girl's questions — one per PERFORMER (fix-5), plus the shipped
    single-question view.

    The returned object keeps every field the pre-fix-5 consumers read (the
    LATEST question overall), and additionally carries `by_performer` so a
    surface that must show «one line per performer» can ask for each.
    """
    surrogate_denied, donor_denied = _closure_flags(events)
    ordered = sorted(events, key=lambda e: e.id)
    anchors: dict[QuestionPerformer, CandidateEvent] = {}
    for ev in ordered:
        if _is_question(ev):
            anchors[_performer_of(ev.payload["question"])] = ev
    if not anchors:
        return QuestionState(
            surrogate_denied_pre_entry=surrogate_denied,
            donor_denied_pre_entry=donor_denied,
        )

    by_performer = {
        performer: _fold_one(
            anchor,
            ordered,
            surrogate_denied=surrogate_denied,
            donor_denied=donor_denied,
        )
        for performer, anchor in anchors.items()
    }
    # The shipped view stays the LATEST ask overall, so no consumer changes in
    # the same step that introduces the per-performer map (norm 7).
    latest_performer = max(anchors, key=lambda perf: anchors[perf].id)
    latest = by_performer[latest_performer]
    return replace(latest, by_performer=by_performer)
