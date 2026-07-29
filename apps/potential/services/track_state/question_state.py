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

from apps.potential.models.enums import EventType, TrackBStageKind
from apps.potential.services.track_state.compute_analyses import compute_analyses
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
    # Change 16 item 8 (owner 2026-07-29): the EARLIER still-unanswered questions
    # of this round, oldest first. A follow-up asked while the doctor is silent
    # appends into the open question's accordion instead of being refused, so the
    # performer keeps ONE line and the manager never has to re-ask through
    # correspondence (where the answer would land in the thread). A ruling closes
    # the whole round, so an answered state carries none.
    pending_ru: tuple[str, ...] = ()
    pending_uz: tuple[str, ...] = ()
    # When the ROUND started — the first question's day, not the latest one's.
    # The wait is counted from it: a follow-up must not reset the clock, or a
    # doctor a week late reads as asked yesterday.
    round_start: date | None = None
    by_performer: Mapping[QuestionPerformer, QuestionState] = field(
        default_factory=dict, repr=False, compare=False
    )

    def for_performer(self, performer: QuestionPerformer) -> QuestionState:
        """This performer's latest question, or an empty state when he has none."""
        return self.by_performer.get(performer, QuestionState())


def _performer_of(question: dict[str, Any]) -> QuestionPerformer:
    """Donor-family asks belong to the SECOND doctor; everything else to the
    first. A lab ask names its performer outright (T12) — the lab has no
    program family to infer it from."""
    if str(question.get("performer") or "") == QuestionPerformer.LAB:
        return QuestionPerformer.LAB
    program = str(question.get("program") or "")
    if program in _DONOR_PROGRAMS and program not in _SURROGATE_PROGRAMS:
        return QuestionPerformer.DOCTOR_2ND
    return QuestionPerformer.DOCTOR_1ST


_DUTY_PERFORMER = {
    _SURROGATE_DUTY: QuestionPerformer.DOCTOR_1ST,
    _DONOR_DUTY: QuestionPerformer.DOCTOR_2ND,
}


def _open_actions_at(
    ordered: list[CandidateEvent], upto_id: int, *, asof: date
) -> set[QuestionPerformer]:
    """Which performers had an OPEN action just before `upto_id`.

    A dispatch opens the doctor's action, his verdict closes it — the same
    pairing the doctor folds use, read here only to tell История А from Б.

    The LAB's action is the whole 🧪 ANALYSES stage, whose lifecycle is far
    richer (no-show, cancel, submit, retake). It is read through
    `compute_analyses`, the ONE fold that owns it — re-deriving «is the lab
    busy» here is exactly the drift §5.3 forbids.
    """
    before = [ev for ev in ordered if ev.id < upto_id]
    open_now: set[QuestionPerformer] = set()
    for ev in before:
        duty = str(ev.payload.get("duty") or "")
        performer = _DUTY_PERFORMER.get(duty)
        if performer is None:
            continue
        if ev.event_type is EventType.SENT_TO_DOCTOR:
            open_now.add(performer)
        elif ev.event_type is EventType.DOCTOR_VERDICT:
            open_now.discard(performer)
    if compute_analyses(before, now=asof).kind is TrackBStageKind.ACTIVE:
        open_now.add(QuestionPerformer.LAB)
    return open_now


def _business_date(ev: CandidateEvent) -> date:
    """The manager-facing day — Tashkent, never the server's UTC day."""
    return ev.created_at.astimezone(TASHKENT).date()


# A formal ask lives on the performer's own message type — the doctor's on
# DOCTOR_MESSAGE, the lab's on LAB_MESSAGE (T12). Both carry the SAME `question`
# payload shape, so ONE fold reads both and no new EventType member was needed.
_ASK_TYPES = frozenset({EventType.DOCTOR_MESSAGE, EventType.LAB_MESSAGE})


def _is_question(ev: CandidateEvent) -> bool:
    return (
        ev.event_type in _ASK_TYPES
        and ev.payload.get("direction") == "manager"
        and isinstance(ev.payload.get("question"), dict)
    )


def _is_lab_answer(ev: CandidateEvent, anchor_id: int) -> bool:
    """The lab replies in its own topic — the shipped reply resolution stamps
    `reply_to_event_id` on it, which is what closes the question (T12).

    The lab has no ruling to record: unlike a doctor's pre-entry decision there
    is no allow/deny, so any reply closes it as ALLOWED («ответ получен»)."""
    return (
        ev.event_type is EventType.LAB_MESSAGE
        and ev.payload.get("direction") == "lab"
        and ev.payload.get("reply_to_event_id") == anchor_id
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


def _pending_of(
    round_questions: list[CandidateEvent], anchor: CandidateEvent
) -> tuple[CandidateEvent, ...]:
    """The round's earlier questions, oldest first — empty once a ruling closed it.

    The anchor is the round's LAST question; anything before it in the same round
    is still unanswered and rides its accordion (change 16 item 8).
    """
    if not round_questions or round_questions[-1].id != anchor.id:
        return ()
    return tuple(round_questions[:-1])


def _latest_answer(
    anchor: CandidateEvent, ordered: list[CandidateEvent]
) -> CandidateEvent | None:
    """The latest event answering `anchor`, or None while it is still open.

    A ruling/cancellation names it outright via `question_event_id`; the lab
    has no ruling to record, so its own reply (stamped `reply_to_event_id`,
    T12) answers it instead.
    """
    answering = [
        ev
        for ev in ordered
        if ev.id > anchor.id
        and (
            (
                ev.payload.get("question_event_id") == anchor.id
                and (ev.event_type in _RULING_TYPES or ev.event_type is _CANCELLED)
            )
            or _is_lab_answer(ev, anchor.id)
        )
    ]
    return answering[-1] if answering else None


def _fold_one(
    anchor: CandidateEvent,
    ordered: list[CandidateEvent],
    *,
    surrogate_denied: bool,
    donor_denied: bool,
    currently_open: set[QuestionPerformer],
    pending: tuple[CandidateEvent, ...] = (),
) -> QuestionState:
    """One performer's latest question + its ruling (the shipped §4.11 logic).

    `currently_open` is which performers have an action open as of the LAST
    event in `ordered` — the same snapshot for every performer folded in one
    `compute_question_state` call, so the caller computes it once instead of
    this function re-walking `ordered` per performer.
    """
    question: dict[str, Any] = anchor.payload["question"]
    performer = _performer_of(question)
    asof = _business_date(anchor)
    was_open = performer in _open_actions_at(ordered, anchor.id, asof=asof)
    still_open = performer in currently_open
    history = (
        QuestionHistory.DURING_OPEN_ACTION if was_open else QuestionHistory.AFTER_CLOSE
    )
    base = QuestionState(
        kind=QuestionStateKind.OPEN,
        ask_date=asof,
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
        pending_ru=tuple(str(e.payload.get("text_ru") or "") for e in pending),
        pending_uz=tuple(str(e.payload.get("text_uz") or "") for e in pending),
        round_start=_business_date(pending[0]) if pending else asof,
    )

    latest = _latest_answer(anchor, ordered)
    if latest is None:
        return base

    if latest.event_type is _CANCELLED:
        # Withdrawn before an answer — the line disappears from every surface.
        return QuestionState(
            surrogate_denied_pre_entry=surrogate_denied,
            donor_denied_pre_entry=donor_denied,
        )
    denied = latest.payload.get("answer") == _DENY_ANSWER
    # A doctor's RULING carries its words in `full_*`; the lab simply writes a
    # message, so its answer is the message text (T12).
    answer_ru = latest.payload.get("full_ru") or latest.payload.get("text_ru")
    answer_uz = latest.payload.get("full_uz") or latest.payload.get("text_uz")
    return QuestionState(
        kind=QuestionStateKind.DENIED if denied else QuestionStateKind.ALLOWED,
        ask_date=base.ask_date,
        close_date=_business_date(latest),
        ask_event_id=anchor.id,
        program=base.program,
        question_ru=base.question_ru,
        question_uz=base.question_uz,
        answer_ru=str(answer_ru or ""),
        answer_uz=str(answer_uz or ""),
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
    # Change 16 item 8: the questions of the performer's CURRENT round. A ruling
    # answers everything asked since the previous one (the sink attaches it to the
    # latest open question), so a closure empties the round.
    rounds: dict[QuestionPerformer, list[CandidateEvent]] = {}
    owner_of: dict[int, QuestionPerformer] = {}
    for ev in ordered:
        if _is_question(ev):
            performer = _performer_of(ev.payload["question"])
            anchors[performer] = ev
            owner_of[ev.id] = performer
            rounds.setdefault(performer, []).append(ev)
        elif ev.event_type in _RULING_TYPES or ev.event_type is _CANCELLED:
            answered = owner_of.get(int(ev.payload.get("question_event_id") or 0))
            if answered is not None:
                rounds[answered] = []
    if not anchors:
        return QuestionState(
            surrogate_denied_pre_entry=surrogate_denied,
            donor_denied_pre_entry=donor_denied,
        )

    # Every performer folded below shares the SAME "as of now" open-action
    # snapshot — compute it once rather than re-walking `ordered` per performer.
    currently_open = _open_actions_at(
        ordered, ordered[-1].id + 1, asof=_business_date(ordered[-1])
    )
    by_performer = {
        performer: _fold_one(
            anchor,
            ordered,
            surrogate_denied=surrogate_denied,
            donor_denied=donor_denied,
            currently_open=currently_open,
            pending=_pending_of(rounds.get(performer, []), anchor),
        )
        for performer, anchor in anchors.items()
    }
    # The shipped view stays the LATEST ask overall, so no consumer changes in
    # the same step that introduces the per-performer map (norm 7).
    latest_performer = max(anchors, key=lambda perf: anchors[perf].id)
    latest = by_performer[latest_performer]
    return replace(latest, by_performer=by_performer)
