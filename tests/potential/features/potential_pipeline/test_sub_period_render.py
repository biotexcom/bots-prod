"""sub_period: text with header+hint, keyboard 4 rows."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import date, datetime

import pytest

from call_bot.models.contact import Contact
from libs.i18n import _lang_var
from potential.features.potential_pipeline.render.sub_period import (
    build_sub_period_keyboard,
    build_sub_period_text,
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
        name="Мухаббатхон Абдурахманова",
        created_at=datetime(2026, 4, 1),
        updated_at=datetime(2026, 4, 1),
    )


def _state_in_time() -> PeriodTrackState:
    return PeriodTrackState(
        kind=TrackStateKind.WAITING_PERIOD,
        expected=date(2026, 4, 25),
        overdue_days=0,
        extension_count=0,
        waiting_event_id=7,
    )


def _state_overdue() -> PeriodTrackState:
    return PeriodTrackState(
        kind=TrackStateKind.WAITING_PERIOD,
        expected=date(2026, 4, 25),
        overdue_days=3,
        waiting_event_id=7,
    )


def _state_extended() -> PeriodTrackState:
    return PeriodTrackState(
        kind=TrackStateKind.WAITING_PERIOD,
        expected=date(2026, 4, 28),
        extension_count=1,
        waiting_event_id=7,
    )


def test_text_in_time_ru(ru: None) -> None:
    _ = ru
    text = build_sub_period_text(
        contact=_contact(),
        state=_state_in_time(),
        now=date(2026, 4, 18),
    )
    assert "👩 Мухаббатхон" in text
    assert "⏳ Ждём месячные до 25.04.2026" in text
    assert "💡 Осталось 7 дней" in text


def test_text_overdue_ru(ru: None) -> None:
    _ = ru
    text = build_sub_period_text(
        contact=_contact(),
        state=_state_overdue(),
        now=date(2026, 4, 28),
    )
    assert "Задерживается на 3 дней — уточни" in text


def test_text_extended_ru(ru: None) -> None:
    _ = ru
    text = build_sub_period_text(
        contact=_contact(),
        state=_state_extended(),
        now=date(2026, 4, 25),
    )
    assert "(перенесено 1 раз)" in text


def test_keyboard_has_four_rows() -> None:
    kb = build_sub_period_keyboard(contact_id=42)
    assert len(kb.inline_keyboard) == 4


def test_keyboard_labels_ru(ru: None) -> None:
    _ = ru
    kb = build_sub_period_keyboard(contact_id=42)
    labels = [b.text for row in kb.inline_keyboard for b in row]
    assert "💊 Пьёт коки" in labels
    assert "📅 Перенести" in labels
    assert "❌ Отменить" in labels
    assert "◀ Назад" in labels


def test_text_in_time_uz(uz: None) -> None:
    _ = uz
    text = build_sub_period_text(
        contact=_contact(),
        state=_state_in_time(),
        now=date(2026, 4, 18),
    )
    assert "Oylik kutilmoqda" in text
    assert "kun qoldi" in text
