"""F2-68 + owner 2026-07-26/27: the question line counts its own days, and the
answer carries NO role tag.

Two owner rulings, one line:
- «🔵 🥼 23 июл. вопрос врачу 7 дн.» — an OPEN question grows a day counter
  exactly like the doctor wait line does, and shows NO counter on the ask day
  (mirrors `waiting_conclusion` / `waiting_conclusion_days`). Before fix-5 the
  line showed the bare ask date forever, so «he asked something once» never
  became «and nobody has answered for a week».
- the «(врач)» clinician tail is GONE from `question_answer_full` — a deliberate
  inversion of f9, which appended it everywhere the composer renders.
"""

from __future__ import annotations

from datetime import date

from apps.potential.features.potential_pipeline.render.question_line import (
    build_question_line,
)
from apps.potential.features.potential_pipeline.templates.analysis_templates import (
    question_answer_full,
)
from apps.potential.services.track_state.question_state import (
    QuestionState,
    QuestionStateKind,
)

_ASK = date(2026, 7, 20)
_TODAY = date(2026, 7, 27)


def _open(ask_date: date = _ASK) -> QuestionState:
    return QuestionState(
        kind=QuestionStateKind.OPEN,
        ask_date=ask_date,
        question_ru="можно ей донором?",
        question_uz="u donor bo'la oladimi?",
    )


def test_an_open_question_grows_a_day_counter() -> None:
    line = build_question_line(_open(), _TODAY)
    assert line is not None
    assert line.text.endswith("вопрос врачу 7 дн."), line.text


def test_no_counter_on_the_ask_day() -> None:
    """Same rule as the doctor wait line: the day it happens carries no count."""
    line = build_question_line(_open(ask_date=_TODAY), _TODAY)
    assert line is not None
    assert line.text.endswith("вопрос врачу"), line.text


def test_a_closed_question_shows_no_counter() -> None:
    """Closed states carry the RULING date, not a waiting count."""
    q = QuestionState(
        kind=QuestionStateKind.ALLOWED,
        ask_date=_ASK,
        close_date=date(2026, 7, 25),
        question_ru="можно?",
        answer_ru="можно",
    )
    line = build_question_line(q, _TODAY)
    assert line is not None
    assert line.text.endswith("вопрос врачу"), line.text


def test_the_answer_carries_no_role_tag() -> None:
    """INVERSION of f9: the «(врач)» tail is gone from every surface the
    composer renders (own line, host accordion, 💤 winner)."""
    ru, uz = question_answer_full(
        question_ru="можно ей донором?",
        question_uz="u donor bo'la oladimi?",
        answer_ru="можно",
        answer_uz="mumkin",
        clinician_kind="surrogate",
    )
    assert "(врач)" not in ru
    assert ru == "Вопрос: можно ей донором? / Ответ: можно"
    assert "(" not in uz.split("Javob:")[-1]
