"""sub_treatment: text with description + end-date hint + 4-button keyboard."""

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
from potential.models.enums import TrackStateKind
from potential.models.track_state import AnalysisTrackState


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


def _contact() -> Contact:
    return Contact(
        id=42,
        name="Маша Иванова",
        created_at=datetime(2026, 4, 1),
        updated_at=datetime(2026, 4, 1),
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


def test_text_in_time_ru(ru: None) -> None:
    text = build_sub_treatment_text(
        contact=_contact(),
        state=_state(),
        now=date(2026, 4, 25),
    )
    assert "Лечится до 02.05.2026" in text
    assert "бесплодие, 2 недели антибиотиков" in text
    assert "Осталось 7 дней" in text


def test_text_in_time_uz(uz: None) -> None:
    text = build_sub_treatment_text(
        contact=_contact(),
        state=_state(),
        now=date(2026, 4, 25),
    )
    assert "Davolanmoqda" in text
    assert "bepushtlik, 2 hafta antibiotik" in text
    assert "kun qoldi" in text


def test_text_extension_count_in_header(ru: None) -> None:
    text = build_sub_treatment_text(
        contact=_contact(),
        state=_state(extension_count=1),
        now=date(2026, 4, 25),
    )
    assert "продлено 1 раз" in text


def test_text_overdue_ru(ru: None) -> None:
    text = build_sub_treatment_text(
        contact=_contact(),
        state=_state(),
        now=date(2026, 5, 10),
    )
    assert "Лечение закончилось 8 дней назад" not in text  # hint boundary
    # -8 => >= -8 threshold: 🔴
    assert "Прошло 8 дней" in text


def test_text_last_day_ru(ru: None) -> None:
    text = build_sub_treatment_text(
        contact=_contact(),
        state=_state(),
        now=date(2026, 5, 2),
    )
    assert "Сегодня последний день" in text


def test_text_truncates_very_long_description_pm_s5_11(ru: None) -> None:
    """PM-S5-11: description > 2000 chars is truncated with hint."""
    long_desc = "x" * 3000
    state = AnalysisTrackState(
        kind=TrackStateKind.TREATMENT_ACTIVE,
        treatment_end_date=date(2026, 5, 2),
        treatment_event_id=10,
        treatment_description_ru=long_desc,
        treatment_description_uz="short",
    )
    text = build_sub_treatment_text(
        contact=_contact(),
        state=state,
        now=date(2026, 4, 25),
    )
    # Text is truncated + contains the truncation hint.
    assert len(text) < 3500  # well under 4096 Telegram limit
    assert "полная история" in text


def test_sub_treatment_renders_expandable_when_full_text_present(ru: None) -> None:
    """S13 §4.1: sub-treatment appends `<blockquote expandable>` after header."""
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
        contact=_contact(),
        state=state,
        now=date(2026, 5, 31),
    )
    expected_block = (
        "<blockquote expandable>"
        "Антибиотики азитромицин + доксициклин 14 дней."
        "</blockquote>"
    )
    assert expected_block in text


def test_sub_treatment_escapes_html_metachars_in_description_and_name(ru: None) -> None:
    """S13 review-pr C1: contact.name + description html.escape on parse_mode=HTML."""
    state = AnalysisTrackState(
        kind=TrackStateKind.TREATMENT_ACTIVE,
        treatment_end_date=date(2026, 5, 2),
        treatment_event_id=10,
        treatment_description_ru="<script>alert(1)</script>",
        treatment_description_uz="x",
    )
    contact = Contact(
        id=1,
        name="Маша <test> & О'Райли",
        created_at=datetime(2026, 4, 1),
        updated_at=datetime(2026, 4, 1),
    )
    text = build_sub_treatment_text(
        contact=contact,
        state=state,
        now=date(2026, 4, 25),
    )
    # Raw HTML must NOT appear; escaped form must.
    assert "<script>" not in text
    assert "&lt;script&gt;" in text
    assert "Маша <test>" not in text
    assert "Маша &lt;test&gt;" in text
    assert "&amp;" in text  # `&` from "& О'Райли"


def test_sub_treatment_omits_expandable_when_full_text_empty(ru: None) -> None:
    """No `<blockquote expandable>` when state.full_ru/full_uz are empty."""
    text = build_sub_treatment_text(
        contact=_contact(),
        state=_state(),  # full_ru/full_uz default to ""
        now=date(2026, 4, 25),
    )
    assert "<blockquote expandable>" not in text


def test_keyboard_has_4_buttons(ru: None) -> None:
    kb = build_sub_treatment_keyboard(contact_id=42)
    flat = [b for row in kb.inline_keyboard for b in row]
    assert len(flat) == 4
    texts = [b.text for b in flat]
    assert any("Пересдача" in t for t in texts)
    assert any("Продлить" in t for t in texts)
    assert any("Не лечилась" in t for t in texts)
    assert any("Назад" in t for t in texts)


def test_keyboard_callback_prefix(ru: None) -> None:
    kb = build_sub_treatment_keyboard(contact_id=42)
    flat = [b for row in kb.inline_keyboard for b in row]
    for b in flat:
        assert b.callback_data is not None
        assert b.callback_data.startswith("trkb:")
