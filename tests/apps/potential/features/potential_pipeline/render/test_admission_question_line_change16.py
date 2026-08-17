"""Change 16 — the admission question and its ruling live on the CARD.

Change 10 deleted the question line on «questions live in the thread». Right for
correspondence, wrong for the ONE class answered by a DECISION: may she enter the
program at all. Those rulings were written to the event store and rendered nowhere,
so the manager read the answer once in the thread, pressed [Прочитано], and the card
kept no trace of it.

The performer still owns ONE line. Which surface it shows follows the shipped two-
histories contract (`QuestionHistory`): a question asked while his action is open
rides that action's accordion; a question asked after it closed is a NEW action and
rewrites the line.
"""

from __future__ import annotations

from collections.abc import Generator
from datetime import UTC, date, datetime
from typing import Any

import pytest

from apps.potential.features.potential_pipeline.render.track_b_doctor_1st_line import (
    build_doctor_1st_lines,
)
from apps.potential.features.potential_pipeline.render.track_b_doctor_2nd_line import (
    build_doctor_2nd_lines,
)
from apps.potential.features.potential_pipeline.render.track_line import TrackLine
from apps.potential.models.candidate_event import CandidateEvent
from apps.potential.models.doctor_1st_state import Doctor1stState
from apps.potential.models.doctor_2nd_state import Doctor2ndState
from apps.potential.models.enums import EventType, TrackBStageKind
from apps.potential.models.treatment_state import TreatmentState
from apps.potential.services.track_state.question_state import (
    QuestionPerformer,
    compute_question_state,
)
from libs.core.i18n import _lang_var

_TODAY = date(2026, 8, 9)


@pytest.fixture(autouse=True)
def _ru() -> Generator[None]:
    token = _lang_var.set("ru")
    yield
    _lang_var.reset(token)


def _ev(
    eid: int, etype: EventType, payload: dict[str, Any], day: int
) -> CandidateEvent:
    return CandidateEvent(
        id=eid,
        contact_id=1,
        event_type=etype,
        payload=payload,
        created_at=datetime(2026, 8, day, 6, 0, tzinfo=UTC),
        created_by=None,
    )


def _asked(
    eid: int, text: str, *, day: int = 7, program: str = "surrogate"
) -> CandidateEvent:
    return _ev(
        eid,
        EventType.DOCTOR_MESSAGE,
        {
            "direction": "manager",
            "text_ru": text,
            "text_uz": text,
            "question": {"kind": "pre_entry", "program": program, "repeat": None},
        },
        day,
    )


def _ruled(
    eid: int,
    *,
    on: int,
    answer: str,
    words: str,
    day: int = 9,
    program: str = "surrogate",
) -> CandidateEvent:
    return _ev(
        eid,
        EventType.PRE_ENTRY_DECISION,
        {
            "question_event_id": on,
            "program": program,
            "answer": answer,
            "full_ru": words,
            "full_uz": words,
            "clinician_kind": "doctor",
        },
        day,
    )


def _d1(
    events: list[CandidateEvent], state: Doctor1stState | None = None
) -> list[TrackLine]:
    return build_doctor_1st_lines(
        state or Doctor1stState(),
        TreatmentState(),
        today=_TODAY,
        question=compute_question_state(events).for_performer(
            QuestionPerformer.DOCTOR_1ST
        ),
    )


def test_an_open_question_paints_the_blue_wait_line() -> None:
    """She was never dispatched — the question IS her doctor action."""
    (line,) = _d1([_asked(10, "У неё одна почка, можно в программу?")])
    assert line.text == "🔵 🥼 7 авг. ждём заключение 2 дн."
    assert line.full_ru == "У неё одна почка, можно в программу?"


def test_a_second_question_appends_into_the_same_accordion() -> None:
    """Owner 2026-07-29: the «already asked» refusal dies — the follow-up becomes
    another line inside the open question's accordion, never a second line."""
    lines = _d1(
        [
            _asked(10, "У неё одна почка, можно в программу?"),
            _asked(11, "И ещё выкидыш был в прошлом году — это меняет дело?", day=8),
        ]
    )
    assert len(lines) == 1
    assert lines[0].full_ru == (
        "У неё одна почка, можно в программу?\n"
        "И ещё выкидыш был в прошлом году — это меняет дело?"
    )
    # The wait started when she FIRST asked — a follow-up must not reset the
    # clock, or a doctor who is a week late looks like he was asked yesterday.
    assert lines[0].text == "🔵 🥼 7 авг. ждём заключение 2 дн."


def test_a_yes_closes_the_line_green_with_the_standard_label() -> None:
    (line,) = _d1(
        [
            _asked(10, "У неё одна почка, можно в программу?"),
            _ruled(11, on=10, answer="yes", words="Одна почка не противопоказание."),
        ]
    )
    assert line.text == "🟢 🥼 9 авг."
    assert line.full_ru == "**Подходит в программу**\n\nОдна почка не противопоказание."


def test_a_when_answer_is_green_and_keeps_the_standard_label() -> None:
    """Owner-locked: «шапки стандартные всегда» — the date lives in the doctor's
    words, never in the header."""
    (line,) = _d1(
        [
            _asked(10, "Родила в марте, кесарево. Можно ей снова?"),
            _ruled(
                11,
                on=10,
                answer="when",
                words="Пусть приходит с 1 марта — после кесарева нужно два года.",
            ),
        ]
    )
    assert line.text == "🟢 🥼 9 авг."
    assert line.full_ru.startswith("**Подходит в программу**\n\n")
    assert "с 1 марта" in line.full_ru


def test_a_no_closes_the_line_red() -> None:
    (line,) = _d1(
        [
            _asked(10, "У неё одна почка, можно в программу?"),
            _ruled(11, on=10, answer="no", words="С одной почкой нельзя."),
        ]
    )
    assert line.text == "🔴 🥼 9 авг."
    assert line.full_ru == "**Не подходит в программу**\n\nС одной почкой нельзя."


def test_the_answer_never_echoes_the_question() -> None:
    (line,) = _d1(
        [
            _asked(10, "У неё одна почка, можно в программу?"),
            _ruled(11, on=10, answer="no", words="С одной почкой нельзя."),
        ]
    )
    assert "одна почка, можно" not in line.full_ru


def test_a_question_during_an_open_dispatch_rides_that_line() -> None:
    """История А: he is already reviewing her set — one blue line, and her
    question rides its accordion instead of opening a second one."""
    events = [
        _ev(
            5,
            EventType.SENT_TO_DOCTOR,
            {"duty": "surrogate_verdict"},
            7,
        ),
        _asked(10, "Кстати, у неё одна почка — это помеха?", day=8),
    ]
    dispatched = Doctor1stState(
        kind=TrackBStageKind.ACTIVE,
        awaiting_conclusion=True,
        sent_on=date(2026, 8, 7),
    )
    lines = _d1(events, dispatched)
    assert len(lines) == 1
    assert lines[0].text == "🔵 🥼 7 авг. ждём заключение 2 дн."
    assert lines[0].full_ru == "Кстати, у неё одна почка — это помеха?"


def test_a_donor_question_paints_the_second_doctor() -> None:
    events = [_asked(10, "Ей 29, можно её донором?", program="donor")]
    lines = build_doctor_2nd_lines(
        Doctor2ndState(),
        today=_TODAY,
        question=compute_question_state(events).for_performer(
            QuestionPerformer.DOCTOR_2ND
        ),
    )
    assert lines[0].text == "🔵 🥼🥼 7 авг. ждём заключение 2 дн."
    assert lines[0].full_ru == "Ей 29, можно её донором?"


def test_without_a_question_the_doctor_line_is_unchanged() -> None:
    """The whole change is additive: a girl with no admission question renders
    exactly as she did before."""
    state = Doctor1stState(
        kind=TrackBStageKind.CLOSED_SUCCESS,
        closed_at=date(2026, 8, 9),
        verdict="approved",
        composed_ru="Все анализы в норме.",
    )
    (line,) = build_doctor_1st_lines(state, TreatmentState(), today=_TODAY)
    assert line.text == "🟢 🥼 <b>Подходит</b> 9 авг."
    assert line.full_ru == "Все анализы в норме."


def test_the_uzbek_branch_speaks_uzbek() -> None:
    events = [
        _asked(10, "Bitta buyragi bor, dasturga mumkinmi?"),
        _ruled(11, on=10, answer="no", words="Bitta buyrak bilan mumkin emas."),
    ]
    token = _lang_var.set("uz")
    try:
        (line,) = _d1(events)
        assert line.full_uz == (
            "**Dasturga to'g'ri kelmaydi**\n\nBitta buyrak bilan mumkin emas."
        )
    finally:
        _lang_var.reset(token)
