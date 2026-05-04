"""UZ-branch tests for Track A templates (mandatory per templates.md §11)."""

from __future__ import annotations

from collections.abc import Iterator

import pytest

from libs.i18n import _lang_var
from potential.features.potential_pipeline.templates.period_templates import (
    CokeActiveTemplates,
    CokeStopTemplates,
    PeriodCancelTemplates,
    PeriodMainLineTemplates,
    PeriodWaitingTemplates,
)


@pytest.fixture
def uz_lang() -> Iterator[None]:
    token = _lang_var.set("uz")
    try:
        yield
    finally:
        _lang_var.reset(token)


def test_main_line_waiting_active_uz(uz_lang: None) -> None:
    """S14 §7.6 Y-format — `🌙 <b>Oylik</b> {DD oy}` for active period."""
    _ = uz_lang
    text = PeriodMainLineTemplates.waiting_active(day_month="25 aprel")
    assert "🌙 <b>Oylik</b>" in text
    assert "25 aprel" in text


def test_main_line_coke_active_uz(uz_lang: None) -> None:
    """S14 §7.6 Y-format — `💊 <b>Koki</b> {DD oy}`."""
    _ = uz_lang
    text = PeriodMainLineTemplates.coke_active(day_month="25 may")
    assert "💊 <b>Koki</b>" in text
    assert "25 may" in text


def test_waiting_picker_title_uz(uz_lang: None) -> None:
    _ = uz_lang
    assert "Qachon" in PeriodWaitingTemplates.picker_title()


def test_coke_active_header_uz(uz_lang: None) -> None:
    _ = uz_lang
    text = CokeActiveTemplates.header(start_iso="25.04.2026")
    assert "Kokini ichmoqda" in text


def test_period_cancel_prompt_uz(uz_lang: None) -> None:
    _ = uz_lang
    text = PeriodCancelTemplates.prompt()
    assert "bekor qilish" in text.lower()


def test_coke_stop_prompt_uz(uz_lang: None) -> None:
    _ = uz_lang
    text = CokeStopTemplates.prompt()
    assert "to'xtatdi" in text.lower()


def test_ru_default() -> None:
    # Default lang is "ru" -- confirm no accidental UZ leak in the new Y-format
    # waiting-active template.
    text = PeriodMainLineTemplates.waiting_active(day_month="25 апреля")
    assert "🌙 <b>Месячные</b>" in text
    assert "Oylik" not in text


