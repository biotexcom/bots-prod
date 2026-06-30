"""Phase S15c1 §3.3 — sub_donor_verdict render: text + 2-button keyboard."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import UTC, date, datetime

import pytest

from apps.call_bot.models.contact import Contact
from apps.call_bot.models.enums import City, ContactStatus
from apps.potential.features.potential_pipeline.callbacks import (
    TrackBSub,
    TrackBSubAction,
)
from apps.potential.features.potential_pipeline.render.sub_donor_verdict import (
    build_sub_donor_verdict_keyboard,
    build_sub_donor_verdict_text,
)
from apps.potential.models.card_data import PotentialCardData
from apps.potential.models.doctor_2nd_state import Doctor2ndState
from apps.potential.models.enums import CardMode, TrackBStageKind, TrackStateKind
from apps.potential.models.track_state import (
    CokeState,
    OtherTrackState,
    PeriodState,
)
from libs.core.i18n import _lang_var


@pytest.fixture
def ru_lang() -> Iterator[None]:
    token = _lang_var.set("ru")
    try:
        yield
    finally:
        _lang_var.reset(token)


@pytest.fixture
def uz_lang() -> Iterator[None]:
    token = _lang_var.set("uz")
    try:
        yield
    finally:
        _lang_var.reset(token)


def _state(*, scheduled_date: date | None = date(2026, 5, 22)) -> Doctor2ndState:
    return Doctor2ndState(
        kind=TrackBStageKind.ACTIVE,
        scheduled_date=scheduled_date,
    )


def _card(doctor_2nd: Doctor2ndState) -> PotentialCardData:
    contact = Contact(
        id=1,
        name="Маша",
        age=28,
        city=City.TASHKENT,
        status=ContactStatus.HOT,
        program_type="surrogate_donor",
        created_at=datetime(2026, 5, 1, tzinfo=UTC),
        updated_at=datetime(2026, 5, 1, tzinfo=UTC),
    )
    return PotentialCardData(
        contact=contact,
        phones=[],
        events=[],
        period=PeriodState(),
        coke=CokeState(),
        doctor_2nd=doctor_2nd,
        track_c=OtherTrackState(kind=TrackStateKind.EMPTY),
        final=None,
        mode=CardMode.NORMAL,
    )


# -- text --------------------------------------------------------------


def test_text_s20_format_ru(ru_lang: None) -> None:
    _ = ru_lang
    text = build_sub_donor_verdict_text(
        card=_card(_state(scheduled_date=date(2026, 5, 22))),
        now=date(2026, 5, 15),
    )
    assert "<b>👩 Маша</b>" in text
    assert "🥼🥼" in text
    assert "22 мая" in text
    assert "2-й врач" not in text


def test_text_s20_format_uz(uz_lang: None) -> None:
    _ = uz_lang
    text = build_sub_donor_verdict_text(
        card=_card(_state(scheduled_date=date(2026, 5, 22))),
        now=date(2026, 5, 15),
    )
    assert "🥼🥼" in text
    assert "22 may" in text
    assert "2-shifokor" not in text


# -- keyboard ----------------------------------------------------------


def test_all_buttons_blue(ru_lang: None) -> None:
    _ = ru_lang
    kb = build_sub_donor_verdict_keyboard(contact_id=42)
    for row in kb.inline_keyboard:
        for btn in row:
            assert btn.style == "primary"


def test_keyboard_layout_2x2_ru(ru_lang: None) -> None:
    """Canonical 2×2 (design §1.3): ok+reschedule / back+rejected."""
    _ = ru_lang
    kb = build_sub_donor_verdict_keyboard(contact_id=42)
    assert [len(row) for row in kb.inline_keyboard] == [2, 2]
    ok_btn, resched_btn = kb.inline_keyboard[0]
    back_btn, rej_btn = kb.inline_keyboard[1]
    assert "🟢" in ok_btn.text
    assert "📅" in resched_btn.text
    assert "Назад" in back_btn.text
    assert "❌" in rej_btn.text


def test_keyboard_callbacks_use_donor_actions(ru_lang: None) -> None:
    _ = ru_lang
    kb = build_sub_donor_verdict_keyboard(contact_id=42)
    ok_btn, resched_btn = kb.inline_keyboard[0]
    back_btn, rej_btn = kb.inline_keyboard[1]
    assert ok_btn.callback_data is not None
    assert resched_btn.callback_data is not None
    assert rej_btn.callback_data is not None
    assert back_btn.callback_data is not None
    assert TrackBSub.unpack(ok_btn.callback_data) == TrackBSub(
        action=TrackBSubAction.DONOR_OK,
        contact_id=42,
    )
    assert TrackBSub.unpack(resched_btn.callback_data) == TrackBSub(
        action=TrackBSubAction.DONOR_RESCHEDULE,
        contact_id=42,
    )
    assert TrackBSub.unpack(rej_btn.callback_data) == TrackBSub(
        action=TrackBSubAction.DONOR_REJECTED,
        contact_id=42,
    )
    assert TrackBSub.unpack(back_btn.callback_data) == TrackBSub(
        action=TrackBSubAction.DONOR_BACK,
        contact_id=42,
    )


def test_keyboard_uz_button_labels(uz_lang: None) -> None:
    _ = uz_lang
    kb = build_sub_donor_verdict_keyboard(contact_id=42)
    ok_btn, resched_btn = kb.inline_keyboard[0]
    back_btn, rej_btn = kb.inline_keyboard[1]
    assert "Mos keladi" in ok_btn.text
    assert "Ko'chirish" in resched_btn.text
    assert "Mos emas" in rej_btn.text
    assert "Orqaga" in back_btn.text
