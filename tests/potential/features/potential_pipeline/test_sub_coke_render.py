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
    state = _state(1)
    text = build_sub_coke_text(
        card=_card(state),
        state=state,
        now=date(2026, 4, 25),
    )
    assert "Kokini ichmoqda" in text
