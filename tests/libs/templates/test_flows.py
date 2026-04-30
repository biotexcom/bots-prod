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
