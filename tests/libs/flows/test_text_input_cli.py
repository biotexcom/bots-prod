"""Tests for libs.flows.text_input_cli — CLI normalization engine."""

from __future__ import annotations

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from libs.flows.text_input_cli import (
    _CONFIRM_WORDS,
    _strip_confirmation_prompt,
    is_confirmation,
)


class TestIsConfirmation:
    @pytest.mark.parametrize(
        "text",
        [
            "да",
            "Да",
            "ДА",
            "подтверждаю",
            "подходит",
            "ок",
            "ok",
            "OK",
            "ha",
            "Ha",
            "yes",
            "Yes",
            "YES",
            "  да  ",
            "да подходит",
            "ок да",
            "yes ok",
        ],
    )
    def test_positive(self, text: str) -> None:
        assert is_confirmation(text) is True

    @pytest.mark.parametrize(
        "text",
        [
            "нет",
            "убери дозировку",
            "исправь",
            "давай",
            "ладно",
            "  ",
            "",
            "дай",
            "подтверждение",
            "да переделай",
            "ок но убери",
        ],
    )
    def test_negative(self, text: str) -> None:
        assert is_confirmation(text) is False


class TestStripConfirmationPrompt:
    def test_simple(self) -> None:
        text = "Железо на протяжении 30 дней.\n\n<b>Подтверждаешь?</b>"
        assert _strip_confirmation_prompt(text) == "Железо на протяжении 30 дней."

    def test_multiline(self) -> None:
        text = "1. Пункт один\n2. Пункт два\n\n<b>Добавил к лечению. Подтверждаешь?</b>"
        assert _strip_confirmation_prompt(text) == "1. Пункт один\n2. Пункт два"

    def test_no_prompt(self) -> None:
        text = "Просто текст без подтверждения"
        assert _strip_confirmation_prompt(text) == "Просто текст без подтверждения"

    def test_empty(self) -> None:
        assert _strip_confirmation_prompt("") == ""

    def test_only_prompt(self) -> None:
        assert _strip_confirmation_prompt("<b>Подтверждаешь?</b>") == ""

    def test_multiple_bold_lines(self) -> None:
        text = "Текст\n<b>Строка 1</b>\n<b>Строка 2</b>"
        assert _strip_confirmation_prompt(text) == "Текст"

    def test_bold_in_middle_preserved(self) -> None:
        text = "Текст с <b>жирным</b> словом\n\n<b>Подтверждаешь?</b>"
        assert _strip_confirmation_prompt(text) == "Текст с <b>жирным</b> словом"


class TestIsConfirmationProperty:
    @given(word=st.sampled_from(sorted(_CONFIRM_WORDS)))
    @settings(max_examples=30)
    def test_any_confirm_word_with_padding(self, word: str) -> None:
        assert is_confirmation(f"  {word}  ") is True

    @given(word=st.sampled_from(sorted(_CONFIRM_WORDS)))
    @settings(max_examples=30)
    def test_any_confirm_word_uppercased(self, word: str) -> None:
        assert is_confirmation(word.upper()) is True

    @given(text=st.text(min_size=1, max_size=100))
    @settings(max_examples=100)
    def test_non_confirm_word_never_confirms(self, text: str) -> None:
        words = text.strip().lower().split()
        if not words or not all(w in _CONFIRM_WORDS for w in words):
            assert is_confirmation(text) is False


class TestStripConfirmationPromptProperty:
    @given(body=st.text(min_size=1, max_size=200).filter(lambda t: "<b>" not in t))
    @settings(max_examples=50)
    def test_text_without_bold_unchanged(self, body: str) -> None:
        assert _strip_confirmation_prompt(body) == body.strip()

    @given(
        body=st.text(min_size=1, max_size=100).filter(
            lambda t: "\n" not in t and "<b>" not in t
        ),
        prompt=st.text(min_size=1, max_size=50).filter(lambda t: "<" not in t),
    )
    @settings(max_examples=50)
    def test_strip_always_removes_trailing_bold(self, body: str, prompt: str) -> None:
        text = f"{body}\n\n<b>{prompt}</b>"
        result = _strip_confirmation_prompt(text)
        assert result == body.strip()
        assert "<b>" not in result or not result.endswith("</b>")
