"""f9 §4.11 — `compute_question_state`, the ONE question-state source.

Covers the anchor (latest manager DOCTOR_MESSAGE carrying a `question` key),
its three closures (pre-entry ruling · repeat-entry ruling · cancel), the
latest-wins supersede, and the chronological per-program closure flags a real
doctor verdict clears again.
"""

from __future__ import annotations

from datetime import UTC, date, datetime
from typing import Any

from apps.potential.models.candidate_event import CandidateEvent
from apps.potential.models.enums import EventType
from apps.potential.services.track_state.question_state import (
    QuestionPerformer,
    QuestionStateKind,
    compute_question_state,
)


def _ev(eid: int, etype: EventType, payload: dict[str, Any]) -> CandidateEvent:
    # 20:00 UTC = the NEXT day in Tashkent (UTC+5) — the fold must render the
    # manager-facing date in business time, not UTC.
    return CandidateEvent(
        id=eid,
        contact_id=1,
        event_type=etype,
        payload=payload,
        created_at=datetime(2026, 7, 19, 20, 0, tzinfo=UTC),
        created_by=None,
    )


def _question_ev(
    *,
    id: int,  # noqa: A002 — mirrors the event's own column name
    program: str = "surrogate",
    text_ru: str = "можно ли её?",
    text_uz: str = "uni mumkinmi?",
    kind: str = "pre_entry",
) -> CandidateEvent:
    return _ev(
        id,
        EventType.DOCTOR_MESSAGE,
        {
            "direction": "manager",
            "text_ru": text_ru,
            "text_uz": text_uz,
            "question": {"kind": kind, "program": program, "repeat": None},
        },
    )


def _pre_entry_ev(
    *,
    id: int,  # noqa: A002
    question_event_id: int,
    program: str = "surrogate",
    answer: str = "no",
    full_ru: str = "",
    full_uz: str = "",
    clinician_kind: str = "doctor",
) -> CandidateEvent:
    return _ev(
        id,
        EventType.PRE_ENTRY_DECISION,
        {
            "question_event_id": question_event_id,
            "program": program,
            "answer": answer,
            "full_ru": full_ru,
            "full_uz": full_uz,
            "clinician_kind": clinician_kind,
        },
    )


def _repeat_ev(
    *,
    id: int,  # noqa: A002
    question_event_id: int,
    answer: str = "yes",
    when_date: str | None = None,
) -> CandidateEvent:
    return _ev(
        id,
        EventType.REPEAT_ENTRY_DECISION,
        {
            "question_event_id": question_event_id,
            "answer": answer,
            "when_date": when_date,
            "clinician_kind": "nurse",
        },
    )


def _cancel_ev(*, id: int, question_event_id: int) -> CandidateEvent:  # noqa: A002
    return _ev(
        id,
        EventType.DOCTOR_QUESTION_CANCELLED,
        {"question_event_id": question_event_id, "full_ru": "передумали"},
    )


def _doctor_verdict_ev(
    *,
    id: int,  # noqa: A002 — mirrors the event's own column name
    duty: str,
    kind: str = "approved",
) -> CandidateEvent:
    return _ev(id, EventType.DOCTOR_VERDICT, {"duty": duty, "kind": kind})


def test_no_events_is_none() -> None:
    assert compute_question_state([]).kind is QuestionStateKind.NONE


def test_open_question() -> None:
    events = [_question_ev(id=10, text_ru="можно ли её?", program="surrogate")]
    q = compute_question_state(events)
    assert q.kind is QuestionStateKind.OPEN
    assert q.ask_event_id == 10
    assert q.program == "surrogate"
    assert q.question_ru == "можно ли её?"
    assert q.ask_date == date(2026, 7, 20)  # Tashkent, not the UTC 19th
    assert q.close_date is None


def test_plain_doctor_message_is_not_a_question() -> None:
    events = [
        _ev(
            10,
            EventType.DOCTOR_MESSAGE,
            {"direction": "manager", "text_ru": "здравствуйте"},
        )
    ]
    assert compute_question_state(events).kind is QuestionStateKind.NONE


def test_pre_entry_deny_closes_and_flags_surrogate() -> None:
    events = [
        _question_ev(id=10, program="surrogate"),
        _pre_entry_ev(
            id=11,
            question_event_id=10,
            program="surrogate",
            answer="no",
            full_ru="нельзя — гипертония",
        ),
    ]
    q = compute_question_state(events)
    assert q.kind is QuestionStateKind.DENIED
    assert q.answer_ru == "нельзя — гипертония"
    assert q.clinician_kind == "doctor"
    assert q.close_date == date(2026, 7, 20)
    assert q.surrogate_denied_pre_entry is True
    assert q.donor_denied_pre_entry is False


def test_pre_entry_allow_closes_without_flags() -> None:
    events = [
        _question_ev(id=10, program="surrogate"),
        _pre_entry_ev(id=11, question_event_id=10, program="surrogate", answer="yes"),
    ]
    q = compute_question_state(events)
    assert q.kind is QuestionStateKind.ALLOWED
    assert q.surrogate_denied_pre_entry is False


def test_surrogate_donor_deny_flags_both_families() -> None:
    events = [
        _question_ev(id=10, program="surrogate_donor"),
        _pre_entry_ev(
            id=11, question_event_id=10, program="surrogate_donor", answer="no"
        ),
    ]
    q = compute_question_state(events)
    assert q.surrogate_denied_pre_entry is True
    assert q.donor_denied_pre_entry is True


def test_later_real_verdict_supersedes_the_flag() -> None:
    events = [
        _question_ev(id=10, program="surrogate"),
        _pre_entry_ev(id=11, question_event_id=10, program="surrogate", answer="no"),
        _doctor_verdict_ev(id=12, duty="surrogate_verdict", kind="approved"),
    ]
    assert compute_question_state(events).surrogate_denied_pre_entry is False


def test_donor_verdict_does_not_clear_the_surrogate_flag() -> None:
    events = [
        _question_ev(id=10, program="surrogate"),
        _pre_entry_ev(id=11, question_event_id=10, program="surrogate", answer="no"),
        _doctor_verdict_ev(id=12, duty="donor_verdict"),
    ]
    assert compute_question_state(events).surrogate_denied_pre_entry is True


def test_later_pre_entry_allow_reopens_the_program() -> None:
    events = [
        _question_ev(id=10, program="donor"),
        _pre_entry_ev(id=11, question_event_id=10, program="donor", answer="no"),
        _question_ev(id=12, program="donor"),
        _pre_entry_ev(id=13, question_event_id=12, program="donor", answer="yes"),
    ]
    q = compute_question_state(events)
    assert q.kind is QuestionStateKind.ALLOWED
    assert q.donor_denied_pre_entry is False


def test_cancel_removes_the_line() -> None:
    events = [
        _question_ev(id=10, program="donor"),
        _cancel_ev(id=11, question_event_id=10),
    ]
    assert compute_question_state(events).kind is QuestionStateKind.NONE


def test_repeat_entry_when_maps_to_allowed() -> None:
    events = [
        _question_ev(id=10, program="surrogate", kind="repeat_entry"),
        _repeat_ev(id=11, question_event_id=10, answer="when", when_date="2026-03-01"),
    ]
    assert compute_question_state(events).kind is QuestionStateKind.ALLOWED


def test_repeat_entry_no_maps_to_denied() -> None:
    events = [
        _question_ev(id=10, program="surrogate", kind="repeat_entry"),
        _repeat_ev(id=11, question_event_id=10, answer="no"),
    ]
    q = compute_question_state(events)
    assert q.kind is QuestionStateKind.DENIED
    # A repeat-entry deny is NOT a pre-entry program closure (§4.7).
    assert q.surrogate_denied_pre_entry is False


def test_latest_ruling_on_the_same_question_wins() -> None:
    events = [
        _question_ev(id=10, program="surrogate"),
        _pre_entry_ev(id=11, question_event_id=10, program="surrogate", answer="no"),
        _pre_entry_ev(id=12, question_event_id=10, program="surrogate", answer="yes"),
    ]
    assert compute_question_state(events).kind is QuestionStateKind.ALLOWED


def test_ruling_on_an_older_question_leaves_the_new_one_open() -> None:
    events = [
        _question_ev(id=10, program="surrogate"),
        _pre_entry_ev(id=11, question_event_id=10, program="surrogate", answer="yes"),
        _question_ev(id=12, program="surrogate"),
    ]
    q = compute_question_state(events)
    assert q.kind is QuestionStateKind.OPEN
    assert q.ask_event_id == 12


def test_a_program_switch_leaves_an_open_doctor_question_where_it_stands() -> None:
    """fix-3 §4.14, owner verbatim: «вопрос врачу не снимается!».

    A switch moves the program column, nothing else: the doctor she already
    asked is still owed his answer, and the NEW program's doctor is a separate,
    immediately allowed ask. This is a GUARD — the fold has no switch arm, and
    it must never grow one.
    """
    asked = [_question_ev(id=10, program="surrogate")]
    switch = _ev(
        11,
        EventType.PROGRAM_SWITCHED,
        {
            "program": "donor",
            "prev_program": "surrogate",
            "decided_by": "manager",
            "full_ru": "хочет быть донором",
            "full_uz": "donor bo'lishni xohlaydi",
        },
    )

    before = compute_question_state(asked).for_performer(QuestionPerformer.DOCTOR_1ST)
    after = compute_question_state([*asked, switch]).for_performer(
        QuestionPerformer.DOCTOR_1ST
    )

    assert after == before
    assert after.kind is QuestionStateKind.OPEN
    second = compute_question_state([*asked, switch]).for_performer(
        QuestionPerformer.DOCTOR_2ND
    )
    assert second.kind is not QuestionStateKind.OPEN
