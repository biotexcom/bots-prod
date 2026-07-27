"""F2-68 + owner 2026-07-27 FINAL: the two question histories.

«вопрос во время действия держит его открытым; вопрос после закрытия — новое
действие, которое перезаписывает».

**История А** — asked WHILE the performer's action was open: the question rides
that line's accordion and keeps the action open; when the verdict lands with the
answer still owed, the question OWNS the line (and the verdict stays readable
below it).

**История Б** — asked AFTER the action closed: a NEW action that rewrites the
line whole.

The fold must also stop being one GLOBAL anchor: a scout ask to the donor doctor
while doctor-1 reviews is two live questions, one per performer (case-3 needs it).
"""

from __future__ import annotations

from datetime import UTC, datetime

from apps.potential.models.candidate_event import CandidateEvent
from apps.potential.models.enums import EventType
from apps.potential.services.track_state.question_state import (
    QuestionHistory,
    QuestionPerformer,
    QuestionStateKind,
    compute_question_state,
)


def _ev(
    ev_id: int, event_type: EventType, payload: dict[str, object]
) -> CandidateEvent:
    return CandidateEvent(
        id=ev_id,
        contact_id=1,
        event_type=event_type,
        payload=payload,
        created_at=datetime(2026, 7, 20, tzinfo=UTC),
        created_by=None,
    )


def _sent_to_doctor(ev_id: int, duty: str = "surrogate_verdict") -> CandidateEvent:
    return _ev(ev_id, EventType.SENT_TO_DOCTOR, {"duty": duty})


def _question(ev_id: int, program: str = "surrogate") -> CandidateEvent:
    return _ev(
        ev_id,
        EventType.DOCTOR_MESSAGE,
        {
            "direction": "manager",
            "text_ru": "можно ей?",
            "question": {"program": program},
        },
    )


def _verdict(ev_id: int, duty: str = "surrogate_verdict") -> CandidateEvent:
    return _ev(ev_id, EventType.DOCTOR_VERDICT, {"duty": duty, "kind": "approved"})


def _answer(ev_id: int, question_event_id: int) -> CandidateEvent:
    return _ev(
        ev_id,
        EventType.PRE_ENTRY_DECISION,
        {
            "question_event_id": question_event_id,
            "program": "surrogate",
            "answer": "yes",
            "full_ru": "можно",
        },
    )


def test_a_question_during_an_open_action_rides_its_host_line() -> None:
    """История А stage 1: the wait line is untouched, the question is in its
    accordion — it is NOT its own action."""
    q = compute_question_state([_sent_to_doctor(1), _question(2)]).for_performer(
        QuestionPerformer.DOCTOR_1ST
    )
    assert q.kind is QuestionStateKind.OPEN
    assert q.history is QuestionHistory.DURING_OPEN_ACTION
    assert q.host_active is True


def test_a_landed_verdict_hands_the_line_to_the_owed_answer() -> None:
    """История А stage 2: the verdict arrives, the answer is still owed — the
    question stops riding and OWNS the line, so the manager sees what is missing."""
    q = compute_question_state(
        [_sent_to_doctor(1), _question(2), _verdict(3)]
    ).for_performer(QuestionPerformer.DOCTOR_1ST)
    assert q.kind is QuestionStateKind.OPEN
    assert q.history is QuestionHistory.DURING_OPEN_ACTION
    assert q.host_active is False


def test_a_question_after_the_action_closed_is_a_new_action() -> None:
    """История Б: asked after the verdict — it rewrites the line whole."""
    q = compute_question_state(
        [_sent_to_doctor(1), _verdict(2), _question(3)]
    ).for_performer(QuestionPerformer.DOCTOR_1ST)
    assert q.history is QuestionHistory.AFTER_CLOSE
    assert q.host_active is False


def test_an_answered_question_closes() -> None:
    q = compute_question_state(
        [_sent_to_doctor(1), _question(2), _verdict(3), _answer(4, 2)]
    ).for_performer(QuestionPerformer.DOCTOR_1ST)
    assert q.kind is QuestionStateKind.ALLOWED


def test_two_performers_hold_two_live_questions() -> None:
    """case-3: a scout ask to the DONOR doctor while doctor-1 reviews. One
    global anchor made this impossible — the newer ask erased the older."""
    events = [
        _sent_to_doctor(1),
        _question(2, program="surrogate"),
        _question(3, program="donor"),
    ]
    state = compute_question_state(events)
    d1 = state.for_performer(QuestionPerformer.DOCTOR_1ST)
    d2 = state.for_performer(QuestionPerformer.DOCTOR_2ND)
    assert d1.kind is QuestionStateKind.OPEN
    assert d2.kind is QuestionStateKind.OPEN
    assert d1.ask_event_id == 2
    assert d2.ask_event_id == 3
    # Mutation-proven gap (post-work): with two live performers the TOP-level
    # single-question view must be the NEWEST ask — min() survived every test.
    assert state.ask_event_id == 3
    assert state.performer is QuestionPerformer.DOCTOR_2ND


def test_the_shipped_single_question_read_still_works() -> None:
    """Every existing consumer reads the fold as ONE question — the latest ask
    stays the default view so nothing breaks in one step."""
    state = compute_question_state([_sent_to_doctor(1), _question(2)])
    assert state.kind is QuestionStateKind.OPEN
    assert state.ask_event_id == 2


def test_a_queen_question_belongs_to_the_first_doctor() -> None:
    """Mutation-proven gap (post-work): `surrogate_donor` is in BOTH program
    families, and dropping the surrogate-exclusion in `_performer_of` routed a
    queen's question to DOCTOR_2ND with every test still green. The queen's
    primary is the SURROGATE doctor (case-4: doctor-1 first, auto-forward
    after); only a pure-donor ask belongs to the donor doctor."""
    state = compute_question_state([_question(2, program="surrogate_donor")])
    assert state.for_performer(QuestionPerformer.DOCTOR_1ST).kind is (
        QuestionStateKind.OPEN
    )
    assert state.for_performer(QuestionPerformer.DOCTOR_2ND).kind is (
        QuestionStateKind.NONE
    )
    assert state.performer is QuestionPerformer.DOCTOR_1ST


def test_cancel_then_reask_opens_the_new_question() -> None:
    """Post-work pin (proven correct by execution, previously unpinned): a
    cancelled ask must not shadow a LATER re-ask — the per-performer anchor is
    the newest ask, and the stale cancel targets only the old id."""
    events = [
        _question(2),
        _ev(3, EventType.DOCTOR_QUESTION_CANCELLED, {"question_event_id": 2}),
        _question(5),
    ]
    q = compute_question_state(events).for_performer(QuestionPerformer.DOCTOR_1ST)
    assert q.kind is QuestionStateKind.OPEN
    assert q.ask_event_id == 5
