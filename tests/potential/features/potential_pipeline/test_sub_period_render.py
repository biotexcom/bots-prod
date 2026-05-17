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
from potential.models.period_enums import PeriodKind
from potential.models.track_state import (
    AnalysisTrackState,
    CokeState,
    DifTrackState,
    OtherTrackState,
    PeriodState,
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


def _card(period: PeriodState) -> PotentialCardData:
    return PotentialCardData(
        contact=Contact(
            id=42,
            name="Мухаббатхон Абдурахманова",
            created_at=datetime(2026, 4, 1),
            updated_at=datetime(2026, 4, 1),
        ),
        phones=[],
        events=[],
        period=period,
        coke=CokeState(),
        track_b=AnalysisTrackState(kind=TrackStateKind.EMPTY),
        track_c=OtherTrackState(kind=TrackStateKind.EMPTY),
        track_d=DifTrackState(),
        final=None,
        mode=CardMode.NORMAL,
    )


def _state_in_time() -> PeriodState:
    return PeriodState(
        kind=PeriodKind.WAITING,
        expected=date(2026, 4, 25),
        overdue_days=0,
        extension_count=0,
        waiting_event_id=7,
    )


def _state_extended() -> PeriodState:
    return PeriodState(
        kind=PeriodKind.WAITING,
        expected=date(2026, 4, 28),
        extension_count=1,
        waiting_event_id=7,
    )


def test_text_s20_format_ru(ru: None) -> None:
    _ = ru
    state = _state_in_time()
    text = build_sub_period_text(
        card=_card(state),
        state=state,
        now=date(2026, 4, 18),
    )
    assert "👩 Мухаббатхон" in text
    assert "🌙" in text
    assert "25 апр." in text
    assert "через 7 дн." in text
    assert "Ждём месячные" not in text


def test_keyboard_2x2_layout(ru: None) -> None:
    _ = ru
    kb = build_sub_period_keyboard(contact_id=42)
    rows = kb.inline_keyboard
    assert len(rows) == 2, f"Expected 2 rows, got {len(rows)}"
    assert [b.text for b in rows[0]] == ["🟢 Начались", "📅 Перенести"]
    assert [b.text for b in rows[1]] == ["◀ Назад", "❌ Отказ"]


def test_keyboard_refusal_button_uz(uz: None) -> None:
    _ = uz
    kb = build_sub_period_keyboard(contact_id=42)
    cancel_btn = kb.inline_keyboard[1][1]
    assert cancel_btn.text == "❌ Rad etish"


def test_all_buttons_blue(ru: None) -> None:
    _ = ru
    kb = build_sub_period_keyboard(contact_id=42)
    for row in kb.inline_keyboard:
        for btn in row:
            assert btn.style == "primary", f"Button '{btn.text}' style={btn.style}"


def test_text_s20_format_uz(uz: None) -> None:
    _ = uz
    state = _state_in_time()
    text = build_sub_period_text(
        card=_card(state),
        state=state,
        now=date(2026, 4, 18),
    )
    assert "🌙" in text
    assert "Oylik kutilmoqda" not in text
