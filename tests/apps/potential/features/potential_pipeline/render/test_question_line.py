"""fix-2 ledger 11 — the question SURFACE is gone from card and list.

Owner 2026-07-29: «вопрос живёт только в треде». The f9 §4.10 line, its
expandable and the list ladder's question rung are removed; the invisible
bookkeeping (`question_state.py`) STAYS — it still gates «уже спрошено», pairs
Q↔A and feeds the brain's STATE.
"""

from __future__ import annotations

from collections.abc import Iterator
from datetime import date

import pytest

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
        question_uz="uni surrogat onaga mumkinmi?",
    )


def test_the_question_renderer_is_gone() -> None:
    """The whole module dies with the surface — a card never draws a question."""
    with pytest.raises(ModuleNotFoundError):
        import apps.potential.features.potential_pipeline.render.question_line  # noqa: F401


def test_the_question_wordings_are_gone() -> None:
    """`question_to_doctor` / `question_to_lab` / `question_answer_full` had the
    line and the idle rung as their only callers."""
    from apps.potential.features.potential_pipeline.templates import (
        analysis_templates,
    )

    for name in ("question_to_doctor", "question_to_lab", "question_answer_full"):
        assert not hasattr(analysis_templates, name), name


def test_the_bookkeeping_survives() -> None:
    """The keep-list (design §4.6/§4.10): gates, Q↔A pairing, brain STATE."""
    q = _open()
    assert q.kind is QuestionStateKind.OPEN
    assert q.question_ru  # still readable for the brain's STATE block
