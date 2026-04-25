"""sub_analyses_result: 3-verdict buttons + dynamic hint by days_since_submit."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import date, datetime

import pytest

from call_bot.models.contact import Contact
from libs.i18n import _lang_var
from potential.features.potential_pipeline.render.sub_analyses_result import (
    build_sub_analyses_result_keyboard,
    build_sub_analyses_result_text,
)
from potential.models.enums import TrackStateKind
from potential.models.track_state import AnalysisTrackState


@pytest.fixture
def ru() -> Iterator[None]:
    t = _lang_var.set("ru")
    try:
        yield
    finally:
        _lang_var.reset(t)


@pytest.fixture
def uz() -> Iterator[None]:
    t = _lang_var.set("uz")
    try:
        yield
    finally:
        _lang_var.reset(t)


def _contact() -> Contact:
    return Contact(
        id=42,
        name="Маша Иванова",
        created_at=datetime(2026, 4, 1),
        updated_at=datetime(2026, 4, 1),
    )


def _state(
    days_since_submit: int = 1,
    *,
    is_retake: bool = False,
) -> AnalysisTrackState:
    return AnalysisTrackState(
        kind=TrackStateKind.ANALYSIS_ACTIVE,
        submitted_at=date(2026, 4, 18),
        submitted_event_id=8,
        days_since_submit=days_since_submit,
        is_retake=is_retake,
    )


def test_text_early_day_shows_normal_hint_ru(ru: None) -> None:
    text = build_sub_analyses_result_text(
        contact=_contact(),
        state=_state(),
        now=date(2026, 4, 19),
    )
    assert "Анализы: сдала 18.04.2026" in text
    assert "Обычный срок" in text


def test_text_day_5_shows_overdue_hint_ru(ru: None) -> None:
    text = build_sub_analyses_result_text(
        contact=_contact(),
        state=_state(),
        now=date(2026, 4, 23),
    )
    assert "5 дней без результата" in text


def test_text_day_8_shows_urgent_hint_ru(ru: None) -> None:
    text = build_sub_analyses_result_text(
        contact=_contact(),
        state=_state(),
        now=date(2026, 4, 26),
    )
    assert "Прошло 8 дней" in text
    assert "🔴" in text


def test_text_retake_header_ru(ru: None) -> None:
    text = build_sub_analyses_result_text(
        contact=_contact(),
        state=_state(is_retake=True),
        now=date(2026, 4, 19),
    )
    assert "Пересдала анализы 18.04.2026" in text


def test_text_uz(uz: None) -> None:
    text = build_sub_analyses_result_text(
        contact=_contact(),
        state=_state(),
        now=date(2026, 4, 19),
    )
    assert "topshirgan" in text
    assert "Odatdagi muddat" in text


def test_keyboard_has_4_buttons(ru: None) -> None:
    kb = build_sub_analyses_result_keyboard(contact_id=42)
    flat = [b for row in kb.inline_keyboard for b in row]
    assert len(flat) == 4
    texts = [b.text for b in flat]
    assert any("Всё ок" in t for t in texts)
    assert any("Лечение" in t for t in texts)
    assert any("Не подходит" in t for t in texts)
    assert any("Назад" in t for t in texts)


def test_keyboard_callback_prefix(ru: None) -> None:
    kb = build_sub_analyses_result_keyboard(contact_id=42)
    flat = [b for row in kb.inline_keyboard for b in row]
    for b in flat:
        assert b.callback_data is not None
        assert b.callback_data.startswith("trkb:")
