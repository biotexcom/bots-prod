"""fix-2 ledger 11 — the ladder's question rung is RE-MAPPED, not deleted.

The f9 question line is gone from the list (change 16 later gave the ADMISSION
question the performer's own line back — this file pins the OLD rung's removal), but
a girl whose only live thing is an open question must NOT vanish off the list:
the winner falls through to her PERFORMER's own stage line (grill §5.10).
"""

from __future__ import annotations

from collections.abc import Generator
from copy import replace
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
from apps.potential.services.track_state.priority import compute_priority_group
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


def test_an_open_question_never_takes_the_row(self_free: None = None) -> None:
    """fix-2 ledger 11: the question is not a list line any more.

    Her row still RENDERS (she does not vanish) — it falls through to her
    performer's own stage line, which is the re-map grill §5.10 demanded."""
    row = _row(question=_open_question())
    text = _text(replace(row, priority_group=compute_priority_group(row)))
    assert "вопрос врачу" not in text
    assert "можно ли её в сурмаму?" not in text
    assert text.strip()  # the girl is still on the list


def test_a_new_girl_stays_new() -> None:
    """INVERSION of f9 clarify 11: the 🆕 row is 🆕 again. Her question does not
    ride beside the badge — it lives on her card until it wins a rung."""
    text = _text(_row(question=_open_question(), priority_group=PriorityGroup.NEW))
    assert "вопрос врачу" not in text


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
