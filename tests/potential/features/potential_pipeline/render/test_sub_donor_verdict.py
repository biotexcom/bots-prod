"""Phase S15c1 §3.3 — sub_donor_verdict render: text + 2-button keyboard."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import UTC, date, datetime

import pytest

from call_bot.models.contact import Contact
from call_bot.models.enums import City, ContactStatus
from libs.i18n import _lang_var
from potential.features.potential_pipeline.callbacks import (
    TrackBSub,
    TrackBSubAction,
)
from potential.features.potential_pipeline.render.sub_donor_verdict import (
    build_sub_donor_verdict_keyboard,
    build_sub_donor_verdict_text,
)
from potential.models.card_data import PotentialCardData
from potential.models.enums import CardMode, TrackStateKind
from potential.models.track_state import (
    AnalysisTrackState,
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
def uz_lang() -> Iterator[None]:
    token = _lang_var.set("uz")
    try:
        yield
    finally:
        _lang_var.reset(token)


def _state(*, donor_verdict_at: date | None = date(2026, 5, 22)) -> AnalysisTrackState:
    return AnalysisTrackState(
        kind=TrackStateKind.WAITING_DONOR_VERDICT,
        substage="donor_2nd_waiting",
        donor_verdict_at=donor_verdict_at,
        verdict="ok",
    )


def _card(state: AnalysisTrackState) -> PotentialCardData:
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
        track_a=PeriodTrackState(),
        track_b=state,
        track_c=OtherTrackState(kind=TrackStateKind.EMPTY),
        final=None,
        mode=CardMode.NORMAL,
    )


# -- text --------------------------------------------------------------


def test_text_s20_format_ru(ru_lang: None) -> None:
    _ = ru_lang
    state = _state(donor_verdict_at=date(2026, 5, 22))
    text = build_sub_donor_verdict_text(
        card=_card(state),
        state=state,
        now=date(2026, 5, 15),
    )
    assert "<b>👩 Маша</b>" in text
    assert "🥼🥼" in text
    assert "22 мая" in text
    assert "2-й врач" not in text


def test_text_s20_format_uz(uz_lang: None) -> None:
    _ = uz_lang
    state = _state(donor_verdict_at=date(2026, 5, 22))
    text = build_sub_donor_verdict_text(
        card=_card(state),
        state=state,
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


def test_keyboard_layout_2_plus_2_ru(ru_lang: None) -> None:
    """S32: 2+2 layout (ok/rejected, back/reschedule)."""
    _ = ru_lang
    kb = build_sub_donor_verdict_keyboard(contact_id=42)
    assert len(kb.inline_keyboard) == 2
    assert len(kb.inline_keyboard[0]) == 2
    assert len(kb.inline_keyboard[1]) == 2
    ok_btn, rej_btn = kb.inline_keyboard[0]
    back_btn, resc_btn = kb.inline_keyboard[1]
    assert "🟢" in ok_btn.text
    assert "🔴" in rej_btn.text
    assert "Назад" in back_btn.text
    assert "Перенести" in resc_btn.text


def test_keyboard_callbacks_use_donor_actions(ru_lang: None) -> None:
    _ = ru_lang
    kb = build_sub_donor_verdict_keyboard(contact_id=42)
    ok_btn, rej_btn = kb.inline_keyboard[0]
    back_btn, resc_btn = kb.inline_keyboard[1]
    assert TrackBSub.unpack(ok_btn.callback_data) == TrackBSub(
        action=TrackBSubAction.DONOR_OK,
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
    assert TrackBSub.unpack(resc_btn.callback_data) == TrackBSub(
        action=TrackBSubAction.DONOR_RESCHEDULE,
        contact_id=42,
    )


def test_keyboard_uz_button_labels(uz_lang: None) -> None:
    _ = uz_lang
    kb = build_sub_donor_verdict_keyboard(contact_id=42)
    ok_btn, rej_btn = kb.inline_keyboard[0]
    back_btn, resc_btn = kb.inline_keyboard[1]
    assert "Tayyor" in ok_btn.text
    assert "Mos emas" in rej_btn.text
    assert "Orqaga" in back_btn.text
    assert "Ko'chirish" in resc_btn.text
