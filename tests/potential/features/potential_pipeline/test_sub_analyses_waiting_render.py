"""sub_analyses_waiting: text with header+hint, keyboard 4 rows."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import date, datetime

import pytest

from call_bot.models.contact import Contact
from libs.i18n import _lang_var
from potential.features.potential_pipeline.render.sub_analyses_waiting import (
    build_sub_analyses_waiting_keyboard,
    build_sub_analyses_waiting_text,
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


def _state_in_time() -> AnalysisTrackState:
    return AnalysisTrackState(
        kind=TrackStateKind.ANALYSIS_ACTIVE,
        appointment_date=date(2026, 4, 22),
        appointment_event_id=7,
        is_retake=False,
    )


def test_text_in_time_ru(ru: None) -> None:
    text = build_sub_analyses_waiting_text(
        contact=_contact(),
        state=_state_in_time(),
        now=date(2026, 4, 19),
    )
    assert "Маша Иванова" in text
    assert "придёт на анализы 22.04.2026" in text
    assert "Осталось 3 дней" in text


def test_text_in_time_uz(uz: None) -> None:
    text = build_sub_analyses_waiting_text(
        contact=_contact(),
        state=_state_in_time(),
        now=date(2026, 4, 19),
    )
    assert "tahlilga keladi" in text
    assert "3 kun qoldi" in text


def test_text_overdue_ru(ru: None) -> None:
    text = build_sub_analyses_waiting_text(
        contact=_contact(),
        state=_state_in_time(),
        now=date(2026, 4, 25),
    )
    assert "Срок прошёл 3 дней назад" in text


def test_text_with_extension_count(ru: None) -> None:
    state = AnalysisTrackState(
        kind=TrackStateKind.ANALYSIS_ACTIVE,
        appointment_date=date(2026, 4, 22),
        appointment_event_id=7,
        is_retake=False,
        extension_count=2,
    )
    text = build_sub_analyses_waiting_text(
        contact=_contact(),
        state=state,
        now=date(2026, 4, 19),
    )
    assert "перенесено 2 раза" in text


def test_text_retake_ru(ru: None) -> None:
    state = AnalysisTrackState(
        kind=TrackStateKind.ANALYSIS_ACTIVE,
        appointment_date=date(2026, 5, 5),
        appointment_event_id=7,
        is_retake=True,
    )
    text = build_sub_analyses_waiting_text(
        contact=_contact(),
        state=state,
        now=date(2026, 5, 2),
    )
    assert "придёт на пересдачу" in text


def test_keyboard_has_4_buttons(ru: None) -> None:
    kb = build_sub_analyses_waiting_keyboard(contact_id=42)
    flat = [b for row in kb.inline_keyboard for b in row]
    assert len(flat) == 4
    texts = [b.text for b in flat]
    assert any("Пришла" in t for t in texts)
    assert any("Перенести" in t for t in texts)
    assert any("Не пришла" in t for t in texts)
    assert any("Назад" in t for t in texts)


def test_keyboard_callback_data_prefix(ru: None) -> None:
    kb = build_sub_analyses_waiting_keyboard(contact_id=42)
    flat = [b for row in kb.inline_keyboard for b in row]
    for b in flat:
        assert b.callback_data is not None
        assert b.callback_data.startswith("trkb:")
