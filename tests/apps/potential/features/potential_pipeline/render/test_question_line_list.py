"""f9 §4.10 / clarify 11 — the open-question line on the LIST row.

An OPEN question must be visible on the row regardless of priority group (a
CLOSED ruling reaches the list through the 💤 idle winner instead).
"""

from __future__ import annotations

from collections.abc import Generator
from datetime import date, datetime

import pytest

from apps.potential.features.potential_pipeline.render.list_view import build_list_text
from apps.potential.models.enums import (
    CardMode,
    PriorityGroup,
    TrackStateKind,
)
from apps.potential.models.list_page import CandidateRow, ListPageData
from apps.potential.models.track_state import (
    CokeState,
    OtherTrackState,
    PeriodState,
)
from apps.potential.services.track_state.question_state import (
    QuestionState,
    QuestionStateKind,
)
from libs.core.i18n import _lang_var

_TODAY = date(2026, 7, 20)


@pytest.fixture(autouse=True)
def _reset_lang() -> Generator[None]:
    token = _lang_var.set("ru")
    yield
    _lang_var.reset(token)


def _row(
    *,
    question: QuestionState,
    priority_group: PriorityGroup = PriorityGroup.IDLE,
) -> CandidateRow:
    return CandidateRow(
        id=1,
        name="Зулфия",
        pipeline_added_at=datetime(2026, 7, 1),
        period=PeriodState(),
        coke=CokeState(),
        track_c=OtherTrackState(kind=TrackStateKind.EMPTY),
        final=None,
        card_mode=CardMode.NORMAL,
        priority_group=priority_group,
        sort_key=(1, 0, 0.0, 1),
        question=question,
    )


def _text(row: CandidateRow) -> str:
    data = ListPageData(
        rows=(row,), page=1, total_pages=1, total=1, filter=None, counts={}
    )
    return build_list_text(data, today=_TODAY)


def _open_question() -> QuestionState:
    return QuestionState(
        kind=QuestionStateKind.OPEN,
        ask_date=date(2026, 7, 20),
        ask_event_id=10,
        question_ru="можно ли её в сурмаму?",
        question_uz="uni surmamaga mumkinmi?",
    )


def test_an_open_question_shows_on_an_idle_row_with_its_expandable() -> None:
    text = _text(_row(question=_open_question()))
    assert "вопрос врачу" in text
    assert "можно ли её в сурмаму?" in text


def test_an_open_question_shows_on_a_NEW_girls_row_too() -> None:
    # The 🆕 template ignores state_lines, so she is routed through the
    # state-lines arm — the question must not vanish with her priority group.
    text = _text(_row(question=_open_question(), priority_group=PriorityGroup.NEW))
    assert "вопрос врачу" in text


def test_a_closed_question_adds_no_row_line() -> None:
    # It reaches the list through the 💤 idle winner instead.
    closed = QuestionState(
        kind=QuestionStateKind.DENIED,
        ask_event_id=10,
        close_date=date(2026, 7, 21),
        question_ru="можно ли её?",
        answer_ru="нельзя",
        clinician_kind="doctor",
    )
    text = _text(_row(question=closed, priority_group=PriorityGroup.NEW))
    assert "вопрос врачу" not in text


def test_a_girl_without_a_question_renders_unchanged() -> None:
    text = _text(_row(question=QuestionState(), priority_group=PriorityGroup.NEW))
    assert "вопрос врачу" not in text
    assert "🆕" in text
