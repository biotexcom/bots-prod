"""f9 §4.10 — the manager-card question line (owner-FIXED shapes).

One template open, one closed; only the colour and the date change, and the
question AND the answer live in the expandable. The exact strings are quoted
from the design block the owner fixed on 2026-07-20.
"""

from __future__ import annotations

from collections.abc import Iterator
from datetime import date

import pytest

from apps.potential.features.potential_pipeline.render.question_line import (
    build_question_line,
)
from apps.potential.features.potential_pipeline.templates.analysis_templates import (
    ReceiveTemplates,
    question_answer_full,
)
from apps.potential.services.track_state.question_state import (
    QuestionState,
    QuestionStateKind,
)
from libs.core.i18n import _lang_var

_TODAY = date(2026, 7, 20)


@pytest.fixture
def uz_lang() -> Iterator[None]:
    token = _lang_var.set("uz")
    try:
        yield
    finally:
        _lang_var.reset(token)


def _open() -> QuestionState:
    return QuestionState(
        kind=QuestionStateKind.OPEN,
        ask_date=date(2026, 7, 20),
        ask_event_id=10,
        program="surrogate",
        question_ru="можно ли её в сурмаму?",
        question_uz="uni surmamaga mumkinmi?",
    )


def _closed(*, allowed: bool) -> QuestionState:
    return QuestionState(
        kind=QuestionStateKind.ALLOWED if allowed else QuestionStateKind.DENIED,
        ask_date=date(2026, 7, 20),
        close_date=date(2026, 7, 21),
        ask_event_id=10,
        program="surrogate",
        question_ru="можно ли её в сурмаму?",
        question_uz="uni surmamaga mumkinmi?",
        answer_ru="можно, с марта" if allowed else "нельзя — гипертония",
        answer_uz="mumkin, martdan" if allowed else "mumkin emas — gipertoniya",
        clinician_kind="chief_doctor" if allowed else "doctor",
    )


def test_no_question_renders_no_line() -> None:
    assert build_question_line(QuestionState(), _TODAY) is None


def test_open_question_line_is_blue_and_dated_by_the_ask() -> None:
    line = build_question_line(_open(), _TODAY)
    assert line is not None
    # The date uses the shared `format_day_month_short` every sibling line
    # uses (design §4.10: «same format_day_month_short») — «20 июл.», not the
    # long «20 июля» of the design's prose illustration.
    assert line.text == f"🔵 🥼 20 июл. {ReceiveTemplates.question_to_doctor()}"
    assert line.full_ru == "Вопрос: можно ли её в сурмаму?"
    assert "Ответ" not in line.full_ru


def test_allowed_question_line_is_green_and_dated_by_the_ruling() -> None:
    line = build_question_line(_closed(allowed=True), _TODAY)
    assert line is not None
    assert line.text == f"🟢 🥼 21 июл. {ReceiveTemplates.question_to_doctor()}"
    assert line.full_ru == (
        # fix-5 INVERSION (owner 2026-07-27): NO role tag — used to end «(главврач)».
        "Вопрос: можно ли её в сурмаму? / Ответ: можно, с марта"
    )


def test_denied_question_line_is_red_and_carries_the_reason() -> None:
    line = build_question_line(_closed(allowed=False), _TODAY)
    assert line is not None
    assert line.text.startswith("🔴 🥼 21 июл.")
    assert line.full_ru == (
        # fix-5 INVERSION: used to end «(врач)».
        "Вопрос: можно ли её в сурмаму? / Ответ: нельзя — гипертония"
    )


def test_the_line_wording_has_its_uz_branch(uz_lang: None) -> None:
    _ = uz_lang
    line = build_question_line(_open(), _TODAY)
    assert line is not None
    assert "shifokorga savol" in line.text


def test_the_composer_never_labels_the_clinician() -> None:
    """fix-5 INVERSION of f9 (owner 2026-07-27): «Вопрос: … / Ответ: …» with NO
    role tag ANYWHERE the composer renders — own line, host accordion, 💤 winner.
    `clinician_kind` is still recorded by the fold and still accepted here; it
    simply no longer reaches the manager's screen."""
    ru, uz = question_answer_full(
        question_ru="можно?",
        question_uz="mumkinmi?",
        answer_ru="да",
        answer_uz="ha",
        clinician_kind="nurse",
    )
    assert ru == "Вопрос: можно? / Ответ: да"
    assert uz == "Savol: mumkinmi? / Javob: ha"
