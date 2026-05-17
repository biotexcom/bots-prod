"""Sub-other render: header text, keyboard structure, bilingual (S14: hints removed)."""

from __future__ import annotations

from datetime import date, datetime

import pytest

from call_bot.models.contact import Contact
from libs.i18n import _lang_var
from potential.features.potential_pipeline.callbacks import (
    TrackCSub,
    TrackCSubAction,
)
from potential.features.potential_pipeline.render.sub_other import (
    build_sub_other_keyboard,
    build_sub_other_text,
)
from potential.models.card_data import PotentialCardData
from potential.models.enums import CardMode, TrackStateKind
from potential.models.track_state import (
    AnalysisTrackState,
    OtherTrackState,
    CokeState,
    PeriodState,
    CokeState,
    PeriodState,
    PeriodTrackState,
)


def _state(
    *,
    description_ru: str = "Кредит закрыть",
    description_uz: str = "Kredit yopish",
    end_date: date,
    extension_count: int = 0,
    full_ru: str = "",
    full_uz: str = "",
) -> OtherTrackState:
    return OtherTrackState(
        kind=TrackStateKind.OTHER_ACTIVE,
        description_ru=description_ru,
        description_uz=description_uz,
        end_date=end_date,
        extension_count=extension_count,
        other_event_id=99,
        full_ru=full_ru,
        full_uz=full_uz,
    )


def _card(track_c: OtherTrackState) -> PotentialCardData:
    return PotentialCardData(
        contact=Contact(
            id=99,
            name="Маша",
            created_at=datetime(2026, 4, 1),
            updated_at=datetime(2026, 4, 1),
        ),
        phones=[],
        events=[],
        period=PeriodState(), coke=CokeState(),
        track_b=AnalysisTrackState(kind=TrackStateKind.EMPTY),
        track_c=track_c,
        final=None,
        mode=CardMode.NORMAL,
    )


@pytest.fixture(autouse=True)
def _reset_lang() -> None:
    _lang_var.set("ru")


def test_body_uses_s20_format() -> None:
    state = _state(end_date=date(2026, 5, 15), full_ru="Закрыть кредит.", full_uz="")
    text = build_sub_other_text(card=_card(state), state=state, now=date(2026, 5, 5))
    assert "🔖" in text
    assert "15 мая" in text
    assert "через 10 дн." in text
    assert "<blockquote expandable>Закрыть кредит.</blockquote>" in text
    assert "💭" not in text


def test_sub_other_omits_expandable_when_full_text_empty() -> None:
    state = _state(end_date=date(2026, 4, 30))
    text = build_sub_other_text(card=_card(state), state=state, now=date(2026, 4, 20))
    assert "<blockquote expandable>" not in text


def test_keyboard_2x2_layout() -> None:
    _lang_var.set("ru")
    kb = build_sub_other_keyboard(contact_id=12345)
    rows = kb.inline_keyboard
    assert len(rows) == 2
    assert [b.text for b in rows[0]] == ["🟢 Готово", "📅 Перенести"]
    assert [b.text for b in rows[1]] == ["◀ Назад", "❌ Отменить"]


def test_all_buttons_blue() -> None:
    _lang_var.set("ru")
    kb = build_sub_other_keyboard(contact_id=42)
    for row in kb.inline_keyboard:
        for btn in row:
            assert btn.style == "primary"


def test_keyboard_each_button_carries_contact_id() -> None:
    cid = 12345
    kb = build_sub_other_keyboard(contact_id=cid)
    expected_actions = {
        TrackCSubAction.OTHER_DONE,
        TrackCSubAction.OTHER_CANCEL,
        TrackCSubAction.OTHER_RESCHEDULE,
        TrackCSubAction.OTHER_BACK,
    }
    seen: set[TrackCSubAction] = set()
    for row in kb.inline_keyboard:
        for btn in row:
            unpacked = TrackCSub.unpack(btn.callback_data or "")
            assert unpacked.contact_id == cid
            seen.add(unpacked.action)
    assert seen == expected_actions
