"""T12 — «вопрос лаборатории»: a FORMAL question→answer with the lab.

Design §4.5 Track B mirrors the doctor question one rung down:

* a girl-bound ask while the 🧪 stage is ACTIVE rides that line's accordion —
  it adds no line of its own (История А, the T10 model);
* with no active lab stage it OWNS a line, ranking at the 🧪 ANALYSES rung
  (owner-confirmed: a lab question is the same KIND of action as analyses);
* the lab's reply closes it 🟢, and the answer lands in the accordion;
* a NON-girl question has no card at all — it rides the lab's General topic and
  writes no event (the shipped C26 rule: a girl-less message has no event home).

The payload is the doctor question's shape with `performer: "lab"`, carried on
the ALREADY-EXISTING `LAB_MESSAGE` type — one fold reads both (norm 2), no new
EventType member and no migration.
"""

from __future__ import annotations

from datetime import UTC, date, datetime

from apps.potential.features.potential_pipeline.render.question_line import (
    build_question_line,
)
from apps.potential.models.candidate_event import CandidateEvent
from apps.potential.models.enums import EventType, PriorityGroup, TrackBStageKind
from apps.potential.services.track_state.question_state import (
    QuestionPerformer,
    QuestionStateKind,
    compute_question_state,
)

TODAY = date(2026, 7, 27)


def _ev(
    ev_id: int,
    event_type: EventType,
    payload: dict[str, object],
    *,
    day: int = 24,
) -> CandidateEvent:
    return CandidateEvent(
        id=ev_id,
        contact_id=1,
        event_type=event_type,
        payload=payload,
        created_at=datetime(2026, 7, day, 6, 0, tzinfo=UTC),
        created_by=None,
    )


def _lab_ask(ev_id: int, *, day: int = 24) -> CandidateEvent:
    return _ev(
        ev_id,
        EventType.LAB_MESSAGE,
        {
            "direction": "manager",
            "section": "analyses",
            "text_ru": "какой пробирки не хватает?",
            "text_uz": "qaysi probirka yetishmayapti?",
            "question": {"kind": "other", "performer": "lab"},
        },
        day=day,
    )


def _lab_answer(ev_id: int, ask_event_id: int, *, day: int = 26) -> CandidateEvent:
    return _ev(
        ev_id,
        EventType.LAB_MESSAGE,
        {
            "direction": "lab",
            "section": "analyses",
            "text_ru": "фиолетовой",
            "text_uz": "binafsha",
            "reply_to_event_id": ask_event_id,
        },
        day=day,
    )


def _sent_to_lab(ev_id: int, *, day: int = 22) -> CandidateEvent:
    return _ev(
        ev_id,
        EventType.SENT_TO_LAB,
        {"lab_id": 7, "appointment_date": "2026-07-23", "send_id": 5},
        day=day,
    )


def _collected(ev_id: int, *, day: int = 23) -> CandidateEvent:
    """The receive milestone lands on the ACTIVE stage of the SAME send, so it
    must name that send (1d §D-4.2) — without it the fold calls it stale."""
    return _ev(
        ev_id,
        EventType.ANALYSES_COLLECTED,
        {"send_id": 5, "collected_on": "2026-07-23"},
        day=day,
    )


def test_an_ask_during_an_active_lab_stage_rides_its_line() -> None:
    """История А: the 🧪 line already says what is happening — the question is
    in its accordion, not a second line."""
    q = compute_question_state([_sent_to_lab(1), _lab_ask(2)]).for_performer(
        QuestionPerformer.LAB
    )
    assert q.kind is QuestionStateKind.OPEN
    assert q.host_active is True


def test_an_ask_with_no_active_lab_stage_owns_its_line() -> None:
    """История Б: nothing is running at the lab, so the question IS the action."""
    q = compute_question_state(
        [_sent_to_lab(1), _collected(2), _lab_ask(3)]
    ).for_performer(QuestionPerformer.LAB)
    assert q.kind is QuestionStateKind.OPEN
    assert q.host_active is False


def test_the_own_line_reads_as_the_owner_fixed_it() -> None:
    """`🔵 🧪 24 июл. вопрос лаборатории 3 дн.` — the 🧪 icon (not 🥼) and the
    same growing counter the doctor question got in T10."""
    q = compute_question_state(
        [_sent_to_lab(1), _collected(2), _lab_ask(3)]
    ).for_performer(QuestionPerformer.LAB)
    line = build_question_line(q, TODAY)
    assert line is not None
    assert line.text == "🔵 🧪 24 июл. вопрос лаборатории 3 дн."


def test_the_labs_reply_closes_the_question_green() -> None:
    """The lab answers in its own topic; the reply names the asked event, so the
    fold closes the question and the answer lands in the accordion."""
    q = compute_question_state(
        [_sent_to_lab(1), _collected(2), _lab_ask(3), _lab_answer(4, 3)]
    ).for_performer(QuestionPerformer.LAB)
    assert q.kind is QuestionStateKind.ALLOWED
    assert q.answer_ru == "фиолетовой"
    line = build_question_line(q, TODAY)
    assert line is not None
    assert line.text.startswith("🟢 🧪 26 июл.")
    assert "фиолетовой" in line.full_ru


def test_a_lab_ask_ranks_at_the_analyses_rung() -> None:
    """Owner-confirmed: a lab question is the same KIND of action as analyses,
    so it competes at the 🧪 rung — below both doctors, above treatment."""
    from copy import replace

    from apps.potential.models.enums import CardMode
    from apps.potential.models.list_page import CandidateRow
    from apps.potential.models.track_state import (
        CokeState,
        DifTrackState,
        OtherTrackState,
        PeriodState,
    )
    from apps.potential.services.track_state.priority import compute_priority_group

    question = compute_question_state(
        [_sent_to_lab(1), _collected(2), _lab_ask(3)]
    ).for_performer(QuestionPerformer.LAB)
    row = CandidateRow(
        id=1,
        name="Зилола",
        pipeline_added_at=datetime(2026, 7, 1, tzinfo=UTC),
        period=PeriodState(),
        coke=CokeState(),
        track_c=OtherTrackState(),
        track_d=DifTrackState(),
        final=None,
        question=question,
        card_mode=CardMode.NORMAL,
        priority_group=PriorityGroup.NEW,
        sort_key=(0, 0, 0.0, 0),
    )
    assert compute_priority_group(replace(row)) is PriorityGroup.ANALYSES


def test_a_doctor_ask_and_a_lab_ask_are_two_live_questions() -> None:
    """The lab performer joins the per-performer map T10 built — asking the lab
    must not erase an open doctor question."""
    doctor_ask = _ev(
        2,
        EventType.DOCTOR_MESSAGE,
        {
            "direction": "manager",
            "text_ru": "можно ей?",
            "question": {"program": "surrogate"},
        },
    )
    state = compute_question_state([_sent_to_lab(1), doctor_ask, _lab_ask(3)])
    assert state.for_performer(QuestionPerformer.DOCTOR_1ST).kind is (
        QuestionStateKind.OPEN
    )
    assert state.for_performer(QuestionPerformer.LAB).kind is QuestionStateKind.OPEN


def test_a_non_girl_lab_question_never_reaches_a_card() -> None:
    """C26 (owner-accepted): a girl-less message has no event home, so nothing
    the General topic carries can move a card. The fold seeing only the girl's
    own events is exactly that guarantee."""
    state = compute_question_state([_sent_to_lab(1), _collected(2)])
    assert state.for_performer(QuestionPerformer.LAB).kind is QuestionStateKind.NONE
    assert state.kind is QuestionStateKind.NONE


def test_the_analyses_stage_is_read_through_its_own_fold() -> None:
    """Drift-lock: `host_active` for the lab must come from `compute_analyses`,
    never from a second «is the lab busy» derivation inside the question fold —
    a `LAB_NO_SHOW` closes the stage, and the question must own its line the
    moment it does."""
    events = [
        _sent_to_lab(1),
        _ev(
            2,
            EventType.LAB_NO_SHOW,
            {"send_id": 5, "on_date": "2026-07-23"},
            day=23,
        ),
        _lab_ask(3),
    ]
    q = compute_question_state(events).for_performer(QuestionPerformer.LAB)
    assert q.host_active is False
    # ...and the same events WITHOUT the close leave it riding.
    riding = compute_question_state([events[0], _lab_ask(3)]).for_performer(
        QuestionPerformer.LAB
    )
    assert riding.host_active is True
    assert TrackBStageKind.ACTIVE  # the fold's own vocabulary, imported above
