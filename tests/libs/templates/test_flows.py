"""FlowPrompts — universal text-input + date-picker prompts (Phase S12 T11)."""

from __future__ import annotations

from collections.abc import Iterator

import pytest

from libs.core.i18n import _lang_var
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
        # D10: code-appended confirm renders bold. MUST be the Markdown form —
        # send_llm_text html-escapes the whole text before converting the
        # Markdown subset, so a literal <b> tag would show as text.
        _lang_var.set("ru")
        assert FlowPrompts.confirm_question() == "**Подтверждаешь?**"

    def test_confirm_question_uz(self, uz_lang: None) -> None:
        _ = uz_lang
        assert FlowPrompts.confirm_question() == "**Tasdiqlaysizmi?**"

    def test_brain_entry_prompt_ru(self) -> None:
        _lang_var.set("ru")
        assert (
            FlowPrompts.brain_entry_prompt()
            == "<b>«Напиши, что сделать, или задай мне вопрос»</b>"
        )

    def test_brain_entry_prompt_uz(self, uz_lang: None) -> None:
        _ = uz_lang
        assert (
            FlowPrompts.brain_entry_prompt()
            == "<b>«Nima qilish kerakligini yozing yoki savol bering»</b>"
        )

    def test_brain_could_not_process_ru(self) -> None:
        _lang_var.set("ru")
        assert "Не получилось обработать" in FlowPrompts.brain_could_not_process()

    def test_brain_could_not_process_uz(self, uz_lang: None) -> None:
        _ = uz_lang
        assert "Qayta ishlab" in FlowPrompts.brain_could_not_process()

    def test_brain_send_file_or_text_ru(self) -> None:
        _lang_var.set("ru")
        assert "Отправьте текст" in FlowPrompts.brain_send_file_or_text()

    def test_brain_send_file_or_text_uz(self, uz_lang: None) -> None:
        _ = uz_lang
        assert "pasport" in FlowPrompts.brain_send_file_or_text()

    def test_confirm_question_renders_real_bold(self) -> None:
        # The end-to-end guarantee D10 actually wants: after the render
        # pipeline's escape+convert, the manager sees a real <b> tag.
        from libs.telegram.markdown_html import md_to_telegram_html

        _lang_var.set("ru")
        html = md_to_telegram_html(f"Текст.\n\n{FlowPrompts.confirm_question()}")
        assert html.endswith("<b>Подтверждаешь?</b>")
        assert "&lt;b&gt;" not in html


def test_brain_saved_screen_stale_uz() -> None:
    token = _lang_var.set("uz")
    try:
        assert (
            "Saqlandi, lekin ekran yangilanmadi"
            in FlowPrompts.brain_saved_screen_stale()
        )
    finally:
        _lang_var.reset(token)


def test_brain_doing_uz() -> None:
    token = _lang_var.set("uz")
    try:
        assert FlowPrompts.brain_doing() == "⏳ Bajaryapman…"
    finally:
        _lang_var.reset(token)


def test_brain_input_failed_uz_branch() -> None:
    token = _lang_var.set("uz")
    try:
        assert "Xabarni qayta ishlab" in FlowPrompts.brain_input_failed()
    finally:
        _lang_var.reset(token)
