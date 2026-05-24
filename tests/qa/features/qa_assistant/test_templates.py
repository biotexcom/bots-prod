from __future__ import annotations

from libs.i18n import _lang_var
from qa.features.qa_assistant.templates import QATemplates


def test_enter_prompt_ru() -> None:
    text = QATemplates.enter_prompt()
    assert "Помощник" in text
    assert "Потенциальные анкеты" in text
    assert "Напишите вопрос" in text


def test_enter_prompt_uz() -> None:
    token = _lang_var.set("uz")
    try:
        text = QATemplates.enter_prompt()
        assert "Yordamchi" in text
        assert "Potensial anketalar" in text
        assert "Savolingizni yozing" in text
    finally:
        _lang_var.reset(token)


def test_thinking_prefix() -> None:
    assert QATemplates.thinking_prefix() == "🤔 "


def test_retry_message_ru() -> None:
    text = QATemplates.retry_message("3/10")
    assert "3/10" in text
    assert "⏳" in text


def test_retry_message_uz() -> None:
    token = _lang_var.set("uz")
    try:
        text = QATemplates.retry_message("3/10")
        assert "3/10" in text
        assert "kuting" in text
    finally:
        _lang_var.reset(token)


def test_compacting_message_ru() -> None:
    text = QATemplates.compacting_message()
    assert "🔄" in text


def test_error_server_ru() -> None:
    text = QATemplates.error_server()
    assert "⚠️" in text


def test_error_timeout_ru() -> None:
    text = QATemplates.error_timeout()
    assert "⚠️" in text


def test_error_limit_ru() -> None:
    text = QATemplates.error_limit()
    assert "⚠️" in text


def test_error_unavailable_ru() -> None:
    text = QATemplates.error_unavailable()
    assert "⚠️" in text


def test_truncated_suffix_ru() -> None:
    text = QATemplates.truncated_suffix()
    assert "⚠️" in text
    assert "Ответ" in text


def test_truncated_suffix_uz() -> None:
    token = _lang_var.set("uz")
    try:
        text = QATemplates.truncated_suffix()
        assert "qisqartirildi" in text.lower()
    finally:
        _lang_var.reset(token)
