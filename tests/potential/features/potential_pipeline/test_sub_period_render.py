"""sub_period: text with header (S14: hints removed), keyboard 4 rows."""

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
from potential.models.card_data import PotentialCardData
from potential.models.enums import CardMode, TrackStateKind
from potential.models.track_state import (
    AnalysisTrackState,
    OtherTrackState,
    PeriodTrackState,
)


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


def _card(track_a: PeriodTrackState) -> PotentialCardData:
    return PotentialCardData(
        contact=Contact(
            id=42,
            name="Мухаббатхон Абдурахманова",
            created_at=datetime(2026, 4, 1),
            updated_at=datetime(2026, 4, 1),
        ),
        phones=[],
        events=[],
        track_a=track_a,
        track_b=AnalysisTrackState(kind=TrackStateKind.EMPTY),
        track_c=OtherTrackState(kind=TrackStateKind.EMPTY),
        final=None,
        mode=CardMode.NORMAL,
    )


def _state_in_time() -> PeriodTrackState:
    return PeriodTrackState(
        kind=TrackStateKind.WAITING_PERIOD,
        expected=date(2026, 4, 25),
        overdue_days=0,
        extension_count=0,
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
    state = _state_in_time()
    text = build_sub_period_text(
        card=_card(state),
        state=state,
        now=date(2026, 4, 18),
    )
    assert "👩 Мухаббатхон" in text
    assert "⏳ Ждём месячные до 25.04.2026" in text


def test_text_extended_ru(ru: None) -> None:
    _ = ru
    state = _state_extended()
    text = build_sub_period_text(
        card=_card(state),
        state=state,
        now=date(2026, 4, 25),
    )
    assert "(перенесено 1 раз)" in text


def test_keyboard_2_1_1_layout_per_rule_6(ru: None) -> None:
    """Phase S14 §7.7 Rule 6: sub_period renders 4 buttons in 2+1+1 layout.

    Row 1: [✅ Начались] [❌ Не начались]      (positive/negative pair)
    Row 2: [📅 Перенести]
    Row 3: [◀ Назад]
    """
    _ = ru
    kb = build_sub_period_keyboard(contact_id=42)
    rows = kb.inline_keyboard
    assert len(rows) == 3, f"Expected 3 rows, got {len(rows)}"
    assert [b.text for b in rows[0]] == ["✅ Начались", "❌ Не начались"]
    assert [b.text for b in rows[1]] == ["📅 Перенести"]
    assert [b.text for b in rows[2]] == ["◀ Назад"]


def test_text_in_time_uz(uz: None) -> None:
    _ = uz
    state = _state_in_time()
    text = build_sub_period_text(
        card=_card(state),
        state=state,
        now=date(2026, 4, 18),
    )
    assert "Oylik kutilmoqda" in text
