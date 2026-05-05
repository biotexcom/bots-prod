"""sub_analyses_result: 3-verdict buttons (S14: dynamic hints removed)."""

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


def test_text_header_ru(ru: None) -> None:
    _ = ru
    state = _state()
    text = build_sub_analyses_result_text(
        card=_card(state),
        state=state,
        now=date(2026, 4, 19),
    )
    assert "Анализы: сдала 18.04.2026" in text


def test_text_retake_header_ru(ru: None) -> None:
    _ = ru
    state = _state(is_retake=True)
    text = build_sub_analyses_result_text(
        card=_card(state),
        state=state,
        now=date(2026, 4, 19),
    )
    assert "Пересдала анализы 18.04.2026" in text


def test_text_uz(uz: None) -> None:
    _ = uz
    state = _state()
    text = build_sub_analyses_result_text(
        card=_card(state),
        state=state,
        now=date(2026, 4, 19),
    )
    assert "topshirgan" in text


def test_keyboard_2_2_1_layout_per_rule_6(ru: None) -> None:
    """Phase S14 §7.7 Rule 6: sub_analyses_result renders 5 buttons in 2+2+1.

    Row 1: [✅ Подходит] [❌ Не подошла]      (positive/negative pair)
    Row 2: [🤒 Лечение] [📅 Перенести]        (secondary actions)
    Row 3: [◀ Назад]
    """
    _ = ru
    kb = build_sub_analyses_result_keyboard(contact_id=42)
    rows = kb.inline_keyboard
    assert len(rows) == 3, f"Expected 3 rows, got {len(rows)}"
    assert [b.text for b in rows[0]] == ["✅ Подходит", "❌ Не подошла"]
    assert [b.text for b in rows[1]] == ["🤒 Лечение", "📅 Перенести"]
    assert [b.text for b in rows[2]] == ["◀ Назад"]


def test_keyboard_callback_prefix(ru: None) -> None:
    _ = ru
    kb = build_sub_analyses_result_keyboard(contact_id=42)
    flat = [b for row in kb.inline_keyboard for b in row]
    for b in flat:
        assert b.callback_data is not None
        assert b.callback_data.startswith("trkb:")
