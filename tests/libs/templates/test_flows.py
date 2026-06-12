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


class TestFlowPromptsConfirmEdit:
    def test_confirm_label_ru(self) -> None:
        _lang_var.set("ru")
        assert "Подтверждаю" in FlowPrompts.confirm_label()

    def test_confirm_label_uz(self, uz_lang: None) -> None:
        _ = uz_lang
        assert "Tasdiqlayman" in FlowPrompts.confirm_label()

    def test_edit_label_ru(self) -> None:
        _lang_var.set("ru")
        assert "Исправить" in FlowPrompts.edit_label()

    def test_edit_label_uz(self, uz_lang: None) -> None:
        _ = uz_lang
        assert "Tuzatish" in FlowPrompts.edit_label()


class TestFlowPromptsConfirmQuestion:
    def test_confirm_question_ru(self) -> None:
        # D10: code-appended confirm renders bold (send_llm_text is HTML-parse).
        _lang_var.set("ru")
        assert FlowPrompts.confirm_question() == "<b>Подтверждаешь?</b>"

    def test_confirm_question_uz(self, uz_lang: None) -> None:
        _ = uz_lang
        assert FlowPrompts.confirm_question() == "<b>Tasdiqlaysizmi?</b>"
