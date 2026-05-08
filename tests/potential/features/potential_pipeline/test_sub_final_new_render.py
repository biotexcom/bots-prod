"""Phase S16b — sub_final_new sub-card text + keyboard tests."""

from __future__ import annotations

from collections.abc import Iterator
from unittest.mock import MagicMock

import pytest

from libs.i18n import _lang_var
from potential.features.potential_pipeline.callbacks import (
    TrackDSub,
    TrackDSubAction,
)
from potential.features.potential_pipeline.render.sub_final_new import (
    build_sub_final_new_keyboard,
    build_sub_final_new_text,
)
from potential.models.card_data import PotentialCardData
from potential.models.track_state import (
    AnalysisTrackState,
    DifTrackState,
    OtherTrackState,
    PeriodTrackState,
)


@pytest.fixture
def ru_lang() -> Iterator[None]:
    token = _lang_var.set("ru")
    try:
        yield
    finally:
        _lang_var.reset(token)


@pytest.fixture
def mock_card() -> PotentialCardData:
    contact = MagicMock()
    contact.id = 42
    contact.name = "Маша Иванова"
    contact.age = 28
    contact.city = "Ташкент"
    contact.program_type = "surrogate_donor"
    contact.height = None
    contact.weight = None
    contact.blood_type = None
    contact.cesarean_count = None
    contact.children_count = None
    return PotentialCardData(
        contact=contact,
        phones=[],
        events=[],
        track_a=PeriodTrackState(),
        track_b=AnalysisTrackState(),
        track_c=OtherTrackState(),
        track_d=DifTrackState(),
    )


def test_sub_final_new_text_contains_header_and_body(
    ru_lang: None,
    mock_card: PotentialCardData,
) -> None:
    _ = ru_lang
    text = build_sub_final_new_text(card=mock_card)
    assert "Маша Иванова" in text
    assert "✈️ Вылет" in text


def test_sub_final_new_text_with_error_banner(
    ru_lang: None,
    mock_card: PotentialCardData,
) -> None:
    _ = ru_lang
    text = build_sub_final_new_text(card=mock_card, error_banner="\n\n🔴 Error")
    assert "🔴 Error" in text


def test_sub_final_new_keyboard_has_4_buttons(ru_lang: None) -> None:
    _ = ru_lang
    kb = build_sub_final_new_keyboard(contact_id=42)
    all_buttons = [btn for row in kb.inline_keyboard for btn in row]
    assert len(all_buttons) == 4


def test_sub_final_new_keyboard_actions(ru_lang: None) -> None:
    _ = ru_lang
    kb = build_sub_final_new_keyboard(contact_id=42)
    actions_found: set[TrackDSubAction] = set()
    for row in kb.inline_keyboard:
        for btn in row:
            assert btn.callback_data is not None
            parsed = TrackDSub.unpack(btn.callback_data)
            actions_found.add(parsed.action)
            assert parsed.contact_id == 42
    assert TrackDSubAction.FLY_OK in actions_found
    assert TrackDSubAction.FLY_SKIP in actions_found
    assert TrackDSubAction.FLY_RESC in actions_found
    assert TrackDSubAction.FLY_BACK in actions_found
