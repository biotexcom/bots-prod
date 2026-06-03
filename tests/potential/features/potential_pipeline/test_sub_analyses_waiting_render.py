"""sub_analyses_waiting: text with header (S14: hints removed), keyboard 4 rows."""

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
from potential.models.analyses_state import AnalysesState
from potential.models.card_data import PotentialCardData
from potential.models.enums import CardMode, TrackBStageKind, TrackStateKind
from potential.models.track_state import (
    AnalysisTrackState,
    CokeState,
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


def _card(analyses: AnalysesState) -> PotentialCardData:
    return PotentialCardData(
        contact=Contact(
            id=42,
            name="Маша Иванова",
            created_at=datetime(2026, 4, 1),
            updated_at=datetime(2026, 4, 1),
        ),
        phones=[],
        events=[],
        period=PeriodState(),
        coke=CokeState(),
        track_b=AnalysisTrackState(kind=TrackStateKind.EMPTY),
        analyses=analyses,
        track_c=OtherTrackState(kind=TrackStateKind.EMPTY),
        final=None,
        mode=CardMode.NORMAL,
    )


def _state_in_time() -> AnalysesState:
    return AnalysesState(
        kind=TrackBStageKind.ACTIVE,
        appointment_date=date(2026, 4, 22),
        appointment_event_id=7,
        is_retake=False,
    )


def test_text_s20_format_ru(ru: None) -> None:
    _ = ru
    text = build_sub_analyses_waiting_text(
        card=_card(_state_in_time()),
        now=date(2026, 4, 14),
    )
    assert "Маша Иванова" in text
    assert "🧪" in text
    assert "22 апр." in text
    assert "через 8 дн." in text
    assert "Статус:" not in text


def test_text_s20_format_uz(uz: None) -> None:
    _ = uz
    text = build_sub_analyses_waiting_text(
        card=_card(_state_in_time()),
        now=date(2026, 4, 14),
    )
    assert "🧪" in text
    assert "tahlilga keladi" not in text


def test_keyboard_2x2_layout(ru: None) -> None:
    _ = ru
    kb = build_sub_analyses_waiting_keyboard(contact_id=42)
    rows = kb.inline_keyboard
    assert len(rows) == 2
    assert [b.text for b in rows[0]] == ["🟢 Сдала", "📅 Перенести"]
    assert [b.text for b in rows[1]] == ["◀ Назад", "❌ Не пришла"]


def test_all_buttons_blue(ru: None) -> None:
    _ = ru
    kb = build_sub_analyses_waiting_keyboard(contact_id=42)
    for row in kb.inline_keyboard:
        for btn in row:
            assert btn.style == "primary"


def test_keyboard_callback_data_prefix(ru: None) -> None:
    _ = ru
    kb = build_sub_analyses_waiting_keyboard(contact_id=42)
    flat = [b for row in kb.inline_keyboard for b in row]
    for b in flat:
        assert b.callback_data is not None
        assert b.callback_data.startswith("trkb:")
