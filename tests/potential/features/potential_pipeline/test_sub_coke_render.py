"""sub_coke: text with header (S14: hints removed); keyboard 3 rows."""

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
            name="Test",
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


def _state(day: int) -> PeriodTrackState:
    return PeriodTrackState(
        kind=TrackStateKind.COKE_ACTIVE,
        coke_start=date(2026, 4, 25),
        coke_day=day,
        coke_event_id=9,
    )


def test_text_header_ru(ru: None) -> None:
    _ = ru
    state = _state(1)
    text = build_sub_coke_text(
        card=_card(state),
        state=state,
        now=date(2026, 4, 25),
    )
    assert "💊 Пьёт коки с 25.04.2026" in text


def test_keyboard_5_buttons_2_2_1_layout(ru: None) -> None:
    """Phase S14 §7.7 Rule 6: sub_coke renders 5 buttons in 2+2+1 layout.

    Row 1: [✅ Закончила курс] [❌ Перестала пить]
    Row 2: [📅 Перенести] [📅 Продлить]
    Row 3: [◀ Назад]
    """
    _ = ru
    kb = build_sub_coke_keyboard(contact_id=42)
    assert len(kb.inline_keyboard) == 3, (
        f"Expected 3 rows, got {len(kb.inline_keyboard)}"
    )
    assert [b.text for b in kb.inline_keyboard[0]] == [
        "✅ Закончила курс",
        "❌ Перестала пить",
    ]
    assert [b.text for b in kb.inline_keyboard[1]] == ["📅 Перенести", "📅 Продлить"]
    assert [b.text for b in kb.inline_keyboard[2]] == ["◀ Назад"]


def test_keyboard_extend_button_carries_coke_extend_action(ru: None) -> None:
    """[📅 Продлить] callback must encode `PeriodSubAction.COKE_EXTEND`."""
    from potential.features.potential_pipeline.callbacks import (
        PeriodSub,
        PeriodSubAction,
    )

    _ = ru
    kb = build_sub_coke_keyboard(contact_id=42)
    extend_btn = kb.inline_keyboard[1][1]
    assert extend_btn.callback_data is not None
    unpacked = PeriodSub.unpack(extend_btn.callback_data)
    assert unpacked.action is PeriodSubAction.COKE_EXTEND
    assert unpacked.contact_id == 42


def test_uz_branch(uz: None) -> None:
    _ = uz
    state = _state(1)
    text = build_sub_coke_text(
        card=_card(state),
        state=state,
        now=date(2026, 4, 25),
    )
    assert "Kokini ichmoqda" in text
