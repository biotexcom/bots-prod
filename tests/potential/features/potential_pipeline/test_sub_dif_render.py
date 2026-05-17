"""Phase S16b / S21a — sub_dif sub-card text + keyboard tests."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import date
from unittest.mock import MagicMock

import pytest

from libs.i18n import _lang_var
from potential.features.potential_pipeline.callbacks import (
    TrackDSub,
    TrackDSubAction,
)
from potential.features.potential_pipeline.render.sub_dif import (
    build_sub_dif_keyboard,
    build_sub_dif_text,
)
from potential.models.card_data import PotentialCardData
from potential.models.enums import TrackStateKind
from potential.models.track_state import (
    AnalysisTrackState,
    DifTrackState,
    OtherTrackState,
    CokeState,
    PeriodState,
    CokeState,
    PeriodState,
    PeriodTrackState,
)


@pytest.fixture
def ru_lang() -> Iterator[None]:
    token = _lang_var.set("ru")
    try:
        yield
    finally:
        _lang_var.reset(token)


def _card(*, dif_date: date | None = None) -> PotentialCardData:
    contact = MagicMock()
    contact.id = 42
    contact.name = "Маша Иванова"
    contact.age = 28
    contact.city = "Ташкент"
    contact.program_type = "surrogate"
    contact.height = None
    contact.weight = None
    contact.blood_type = None
    contact.cesarean_count = None
    contact.children_count = None
    return PotentialCardData(
        contact=contact,
        phones=[],
        events=[],
        period=PeriodState(), coke=CokeState(),
        track_b=AnalysisTrackState(kind=TrackStateKind.EMPTY),
        track_c=OtherTrackState(kind=TrackStateKind.EMPTY),
        track_d=DifTrackState(dif_date=dif_date),
    )


def test_body_uses_s20_format_with_dif_date(ru_lang: None) -> None:
    _ = ru_lang
    card = _card(dif_date=date(2026, 5, 25))
    text = build_sub_dif_text(card=card, now=date(2026, 5, 15))
    assert "💉" in text
    assert "25 мая" in text
    assert "через 10 дн." in text
    assert "ДИФ" not in text


def test_body_fallback_when_no_dif_date(ru_lang: None) -> None:
    _ = ru_lang
    card = _card(dif_date=None)
    text = build_sub_dif_text(card=card, now=date(2026, 5, 15))
    assert "💉 ДИФ" in text


def test_sub_dif_text_with_error_banner(ru_lang: None) -> None:
    _ = ru_lang
    card = _card()
    text = build_sub_dif_text(card=card, error_banner="\n\n🔴 Error")
    assert "🔴 Error" in text


def test_keyboard_2x2_layout(ru_lang: None) -> None:
    _ = ru_lang
    kb = build_sub_dif_keyboard(contact_id=42)
    rows = kb.inline_keyboard
    assert len(rows) == 2
    assert [b.text for b in rows[0]] == ["🟢 Уколола", "📅 Перенести"]
    assert [b.text for b in rows[1]] == ["◀ Назад", "❌ Отменить"]


def test_all_buttons_blue(ru_lang: None) -> None:
    _ = ru_lang
    kb = build_sub_dif_keyboard(contact_id=42)
    for row in kb.inline_keyboard:
        for btn in row:
            assert btn.style == "primary"


def test_sub_dif_keyboard_actions(ru_lang: None) -> None:
    _ = ru_lang
    kb = build_sub_dif_keyboard(contact_id=42)
    actions_found: set[TrackDSubAction] = set()
    for row in kb.inline_keyboard:
        for btn in row:
            assert btn.callback_data is not None
            parsed = TrackDSub.unpack(btn.callback_data)
            actions_found.add(parsed.action)
            assert parsed.contact_id == 42
    assert TrackDSubAction.DIF_OK in actions_found
    assert TrackDSubAction.DIF_SKIP in actions_found
    assert TrackDSubAction.DIF_RESC in actions_found
    assert TrackDSubAction.DIF_BACK in actions_found
