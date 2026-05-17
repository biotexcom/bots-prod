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
from potential.models.period_enums import CokeKind, PeriodKind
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


def _card(coke: CokeState) -> PotentialCardData:
    return PotentialCardData(
        contact=Contact(
            id=42,
            name="Test",
            created_at=datetime(2026, 4, 1),
            updated_at=datetime(2026, 4, 1),
        ),
        phones=[],
        events=[],
        period=PeriodState(kind=PeriodKind.STARTED),
        coke=coke,
        track_b=AnalysisTrackState(kind=TrackStateKind.EMPTY),
        track_c=OtherTrackState(kind=TrackStateKind.EMPTY),
        track_d=DifTrackState(),
        final=None,
        mode=CardMode.NORMAL,
    )


def _state(day: int) -> CokeState:
    return CokeState(
        kind=CokeKind.ACTIVE,
        coke_start=date(2026, 4, 25),
        coke_day=day,
        coke_event_id=9,
    )


def test_body_uses_coke_track_line_format(ru: None) -> None:
    _ = ru
    state = _state(5)
    text = build_sub_coke_text(
        card=_card(state),
        state=state,
        now=date(2026, 4, 29),
    )
    assert "💊" in text
    assert "5/21" in text
    assert "Пьёт коки" not in text


def test_keyboard_2x2_layout(ru: None) -> None:
    _ = ru
    kb = build_sub_coke_keyboard(contact_id=42)
    rows = kb.inline_keyboard
    assert len(rows) == 2
    assert [b.text for b in rows[0]] == ["🟢 Готово", "📅 Продлить"]
    assert [b.text for b in rows[1]] == ["◀ Назад", "❌ Перестала"]


def test_all_buttons_blue(ru: None) -> None:
    _ = ru
    kb = build_sub_coke_keyboard(contact_id=42)
    for row in kb.inline_keyboard:
        for btn in row:
            assert btn.style == "primary"


def test_extend_button_danger_after_one_extension(ru: None) -> None:
    _ = ru
    kb = build_sub_coke_keyboard(contact_id=42, extension_count=1)
    extend_btn = kb.inline_keyboard[0][1]
    assert extend_btn.style == "danger"


def test_extend_button_primary_before_extension(ru: None) -> None:
    _ = ru
    kb = build_sub_coke_keyboard(contact_id=42, extension_count=0)
    extend_btn = kb.inline_keyboard[0][1]
    assert extend_btn.style == "primary"


def test_uz_branch(uz: None) -> None:
    _ = uz
    state = _state(5)
    text = build_sub_coke_text(
        card=_card(coke=state),
        state=state,
        now=date(2026, 4, 29),
    )
    assert "💊" in text
    assert "Kokini ichmoqda" not in text
