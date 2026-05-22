"""FlowPrompts — universal text-input + date-picker prompts (Phase S12 T11)."""

from __future__ import annotations

from collections.abc import Iterator

import pytest

from libs.i18n import _lang_var
from libs.templates.flows import FlowPrompts


@pytest.fixture
def uz_lang() -> Iterator[None]:
    token = _lang_var.set("uz")
    try:
        yield
    finally:
        _lang_var.reset(token)


def test_text_input_ru() -> None:
    """Default RU branch."""
    assert FlowPrompts.text_input() == "<b>«Введите текст…»</b>"


def test_text_input_uz(uz_lang: None) -> None:
    _ = uz_lang
    assert FlowPrompts.text_input() == "<b>«Matn kiriting…»</b>"


def test_date_picker_ru() -> None:
    assert FlowPrompts.date_picker() == "<b>«Выбери дату»</b>"


def test_date_picker_uz(uz_lang: None) -> None:
    _ = uz_lang
    assert FlowPrompts.date_picker() == "<b>«Sanani tanlang»</b>"


# ===== S43: per-track LLM prompt functions =====

_LLM_PROMPTS = [
    ("flow_prompt_analyses", "🧪"),
    ("flow_prompt_doctor_rejected", "🔴 🥼"),
    ("flow_prompt_treatment", "🤒"),
    ("flow_prompt_period", "🌙"),
    ("flow_prompt_coke", "💊"),
    ("flow_prompt_other", "📋"),
    ("flow_prompt_dif", "💉"),
    ("flow_prompt_flight", "✈️"),
    ("flow_prompt_archive", "📦"),
    ("flow_prompt_return_queue", "↩️"),
]


@pytest.mark.parametrize("fn_name,emoji", _LLM_PROMPTS)
async def test_llm_prompt_ru(fn_name: str, emoji: str) -> None:
    from libs.templates import flows as m

    fn = getattr(m, fn_name)
    result = await fn(0, 0, "ru")
    assert result == f"<b>«{emoji} Введите текст…»</b>"


@pytest.mark.parametrize("fn_name,emoji", _LLM_PROMPTS)
async def test_llm_prompt_uz(fn_name: str, emoji: str, uz_lang: None) -> None:
    _ = uz_lang
    from libs.templates import flows as m

    fn = getattr(m, fn_name)
    result = await fn(0, 0, "uz")
    assert result == f"<b>«{emoji} Matn kiriting…»</b>"


# ===== S43: per-track date picker methods =====

_DATE_PROMPTS = [
    ("date_picker_analyses", "🧪"),
    ("date_picker_doctor", "🥼"),
    ("date_picker_doctor_2nd", "🥼🥼"),
    ("date_picker_doctor_rejected", "🔴 🥼"),
    ("date_picker_treatment", "🤒"),
    ("date_picker_period", "🌙"),
    ("date_picker_coke", "💊"),
    ("date_picker_other", "📋"),
    ("date_picker_dif", "💉"),
    ("date_picker_flight", "✈️"),
]


@pytest.mark.parametrize("method_name,emoji", _DATE_PROMPTS)
def test_date_picker_track_ru(method_name: str, emoji: str) -> None:
    method = getattr(FlowPrompts, method_name)
    assert method() == f"<b>«{emoji} Выбери дату»</b>"


@pytest.mark.parametrize("method_name,emoji", _DATE_PROMPTS)
def test_date_picker_track_uz(
    method_name: str,
    emoji: str,
    uz_lang: None,
) -> None:
    _ = uz_lang
    method = getattr(FlowPrompts, method_name)
    assert method() == f"<b>«{emoji} Sanani tanlang»</b>"
