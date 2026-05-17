"""sub_treatment: text with description (S14: hints removed) + 5-button keyboard."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import date, datetime

import pytest

from call_bot.models.contact import Contact
from libs.i18n import _lang_var
from potential.features.potential_pipeline.render.sub_treatment import (
    build_sub_treatment_keyboard,
    build_sub_treatment_text,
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


def _card(
    track_b: AnalysisTrackState,
    *,
    name: str = "Маша Иванова",
) -> PotentialCardData:
    return PotentialCardData(
        contact=Contact(
            id=42,
            name=name,
            created_at=datetime(2026, 4, 1),
            updated_at=datetime(2026, 4, 1),
        ),
        phones=[],
        events=[],
        period=PeriodState(), coke=CokeState(),
        track_b=track_b,
        track_c=OtherTrackState(kind=TrackStateKind.EMPTY),
        final=None,
        mode=CardMode.NORMAL,
    )


def _state(*, extension_count: int = 0) -> AnalysisTrackState:
    return AnalysisTrackState(
        kind=TrackStateKind.TREATMENT_ACTIVE,
        treatment_end_date=date(2026, 5, 2),
        treatment_event_id=10,
        treatment_description_ru="бесплодие, 2 недели антибиотиков",
        treatment_description_uz="bepushtlik, 2 hafta antibiotik",
        treatment_extension_count=extension_count,
    )


def test_text_s20_format_ru(ru: None) -> None:
    _ = ru
    state = _state()
    text = build_sub_treatment_text(
        card=_card(state),
        state=state,
        now=date(2026, 4, 25),
    )
    assert "🤒" in text
    assert "2 мая" in text
    assert "через 7 дн." in text
    assert "Лечится до" not in text


def test_sub_treatment_renders_expandable_when_full_text_present(ru: None) -> None:
    """S13 §4.1: sub-treatment appends `<blockquote expandable>` after header."""
    _ = ru
    state = AnalysisTrackState(
        kind=TrackStateKind.TREATMENT_ACTIVE,
        treatment_end_date=date(2026, 6, 14),
        treatment_event_id=11,
        treatment_description_ru="Хламидиоз",
        treatment_description_uz="Xlamidioz",
        short_ru="Хламидиоз",
        short_uz="Xlamidioz",
        full_ru="Антибиотики азитромицин + доксициклин 14 дней.",
        full_uz="Antibiotik 14 kun.",
    )
    text = build_sub_treatment_text(
        card=_card(state),
        state=state,
        now=date(2026, 5, 31),
    )
    expected_block = (
        "<blockquote expandable>"
        "Антибиотики азитромицин + доксициклин 14 дней."
        "</blockquote>"
    )
    assert expected_block in text


def test_sub_treatment_escapes_html_in_name(ru: None) -> None:
    _ = ru
    state = _state()
    text = build_sub_treatment_text(
        card=_card(state, name="Маша <test> & О'Райли"),
        state=state,
        now=date(2026, 4, 25),
    )
    assert "Маша <test>" not in text
    assert "Маша &lt;test&gt;" in text
    assert "&amp;" in text


def test_sub_treatment_omits_expandable_when_full_text_empty(ru: None) -> None:
    """No `<blockquote expandable>` when state.full_ru/full_uz are empty."""
    _ = ru
    state = _state()  # full_ru/full_uz default to ""
    text = build_sub_treatment_text(
        card=_card(state),
        state=state,
        now=date(2026, 4, 25),
    )
    assert "<blockquote expandable>" not in text


def test_keyboard_2x2_layout(ru: None) -> None:
    """S32: Готова/Продлить, Назад/Не лечится."""
    _ = ru
    kb = build_sub_treatment_keyboard(contact_id=42)
    rows = kb.inline_keyboard
    assert len(rows) == 2
    assert [b.text for b in rows[0]] == ["🟢 Готова", "📅 Продлить"]
    assert [b.text for b in rows[1]] == ["◀ Назад", "❌ Не лечится"]


def test_all_buttons_blue(ru: None) -> None:
    _ = ru
    kb = build_sub_treatment_keyboard(contact_id=42)
    for row in kb.inline_keyboard:
        for btn in row:
            assert btn.style == "primary"


def test_keyboard_callback_prefix(ru: None) -> None:
    _ = ru
    kb = build_sub_treatment_keyboard(contact_id=42)
    flat = [b for row in kb.inline_keyboard for b in row]
    for b in flat:
        assert b.callback_data is not None
        assert b.callback_data.startswith("trkb:")
