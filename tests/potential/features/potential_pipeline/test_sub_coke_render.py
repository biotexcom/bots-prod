"""sub_coke: text with header+hint; keyboard 3 rows."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import date, datetime

import pytest

from call_bot.models.contact import Contact
from libs.i18n import _lang_var
from potential.features.potential_pipeline.render.sub_coke import (
    build_sub_coke_keyboard,
    build_sub_coke_text,
)
from potential.models.enums import TrackStateKind
from potential.models.track_state import PeriodTrackState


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
        name="Test",
        created_at=datetime(2026, 4, 1),
        updated_at=datetime(2026, 4, 1),
    )


def _state(day: int) -> PeriodTrackState:
    return PeriodTrackState(
        kind=TrackStateKind.COKE_ACTIVE,
        coke_start=date(2026, 4, 25),
        coke_day=day,
        coke_event_id=9,
    )


def test_day_1_ru(ru: None) -> None:
    _ = ru
    text = build_sub_coke_text(
        contact=_contact(),
        state=_state(1),
        now=date(2026, 4, 25),
    )
    assert "💊 Пьёт коки с 25.04.2026" in text
    assert "💡 День 1 из 21" in text


def test_day_7_ru(ru: None) -> None:
    _ = ru
    text = build_sub_coke_text(
        contact=_contact(),
        state=_state(7),
        now=date(2026, 5, 1),
    )
    assert "💡 День 7 из 21" in text


def test_day_21_last_ru(ru: None) -> None:
    _ = ru
    text = build_sub_coke_text(
        contact=_contact(),
        state=_state(21),
        now=date(2026, 5, 15),
    )
    assert "✅ Сегодня последний день" in text


def test_day_22_overdue_ru(ru: None) -> None:
    _ = ru
    text = build_sub_coke_text(
        contact=_contact(),
        state=_state(22),
        now=date(2026, 5, 16),
    )
    assert "🔴 Курс закончился" in text


def test_keyboard_has_three_rows() -> None:
    kb = build_sub_coke_keyboard(contact_id=42)
    assert len(kb.inline_keyboard) == 3


def test_keyboard_labels_ru(ru: None) -> None:
    _ = ru
    kb = build_sub_coke_keyboard(contact_id=42)
    labels = [b.text for row in kb.inline_keyboard for b in row]
    assert "✅ Закончила курс" in labels
    assert "❌ Перестала пить" in labels
    assert "◀ Назад" in labels


def test_uz_branch(uz: None) -> None:
    _ = uz
    text = build_sub_coke_text(
        contact=_contact(),
        state=_state(1),
        now=date(2026, 4, 25),
    )
    assert "Kokini ichmoqda" in text
