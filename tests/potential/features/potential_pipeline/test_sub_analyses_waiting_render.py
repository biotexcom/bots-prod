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


def _card(track_b: AnalysisTrackState) -> PotentialCardData:
    return PotentialCardData(
        contact=Contact(
            id=42,
            name="Маша Иванова",
            created_at=datetime(2026, 4, 1),
            updated_at=datetime(2026, 4, 1),
        ),
        phones=[],
        events=[],
        track_a=PeriodTrackState(kind=TrackStateKind.EMPTY),
        track_b=track_b,
        track_c=OtherTrackState(kind=TrackStateKind.EMPTY),
        final=None,
        mode=CardMode.NORMAL,
    )


def _state_in_time() -> AnalysisTrackState:
    return AnalysisTrackState(
        kind=TrackStateKind.ANALYSIS_ACTIVE,
        appointment_date=date(2026, 4, 22),
        appointment_event_id=7,
        is_retake=False,
    )


def test_text_in_time_ru(ru: None) -> None:
    _ = ru
    state = _state_in_time()
    text = build_sub_analyses_waiting_text(
        card=_card(state),
        state=state,
        now=date(2026, 4, 19),
    )
    assert "Маша Иванова" in text
    assert "придёт на анализы 22.04.2026" in text


def test_text_in_time_uz(uz: None) -> None:
    _ = uz
    state = _state_in_time()
    text = build_sub_analyses_waiting_text(
        card=_card(state),
        state=state,
        now=date(2026, 4, 19),
    )
    assert "tahlilga keladi" in text


def test_text_with_extension_count(ru: None) -> None:
    _ = ru
    state = AnalysisTrackState(
        kind=TrackStateKind.ANALYSIS_ACTIVE,
        appointment_date=date(2026, 4, 22),
        appointment_event_id=7,
        is_retake=False,
        extension_count=2,
    )
    text = build_sub_analyses_waiting_text(
        card=_card(state),
        state=state,
        now=date(2026, 4, 19),
    )
    assert "перенесено 2 раза" in text


def test_text_retake_ru(ru: None) -> None:
    _ = ru
    state = AnalysisTrackState(
        kind=TrackStateKind.ANALYSIS_ACTIVE,
        appointment_date=date(2026, 5, 5),
        appointment_event_id=7,
        is_retake=True,
    )
    text = build_sub_analyses_waiting_text(
        card=_card(state),
        state=state,
        now=date(2026, 5, 2),
    )
    assert "придёт на пересдачу" in text


def test_keyboard_2_1_1_layout_per_rule_6(ru: None) -> None:
    """Phase S14 §7.7 Rule 6: sub_analyses_waiting renders 4 buttons in 2+1+1.

    Row 1: [✅ Сдала] [❌ Не пришла]      (positive/negative pair)
    Row 2: [📅 Перенести]
    Row 3: [◀ Назад]
    """
    _ = ru
    kb = build_sub_analyses_waiting_keyboard(contact_id=42)
    rows = kb.inline_keyboard
    assert len(rows) == 3, f"Expected 3 rows, got {len(rows)}"
    assert [b.text for b in rows[0]] == ["✅ Сдала", "❌ Не пришла"]
    assert [b.text for b in rows[1]] == ["📅 Перенести"]
    assert [b.text for b in rows[2]] == ["◀ Назад"]


def test_keyboard_callback_data_prefix(ru: None) -> None:
    _ = ru
    kb = build_sub_analyses_waiting_keyboard(contact_id=42)
    flat = [b for row in kb.inline_keyboard for b in row]
    for b in flat:
        assert b.callback_data is not None
        assert b.callback_data.startswith("trkb:")
