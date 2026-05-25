from __future__ import annotations

from libs.i18n import _lang_var
from libs.templates.claude_streaming import ClaudeStreamingTemplates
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
    assert ClaudeStreamingTemplates.thinking_prefix() == "🤔 "


def test_retry_message_ru() -> None:
    text = ClaudeStreamingTemplates.retry_message("3/10")
    assert "3/10" in text
    assert "⏳" in text


def test_retry_message_uz() -> None:
    token = _lang_var.set("uz")
    try:
        text = ClaudeStreamingTemplates.retry_message("3/10")
        assert "3/10" in text
        assert "kuting" in text
    finally:
        _lang_var.reset(token)


def test_compacting_message_ru() -> None:
    text = ClaudeStreamingTemplates.compacting_message()
    assert "🔄" in text


def test_classify_error_server() -> None:
    assert "⚠️" in ClaudeStreamingTemplates.classify_error("unknown error")


def test_classify_error_timeout() -> None:
    assert "⚠️" in ClaudeStreamingTemplates.classify_error("timeout")


def test_classify_error_limit() -> None:
    assert "⚠️" in ClaudeStreamingTemplates.classify_error("rate limit exceeded")


def test_truncated_suffix_ru() -> None:
    text = ClaudeStreamingTemplates.truncated_suffix()
    assert "⚠️" in text
    assert "Ответ" in text


def test_truncated_suffix_uz() -> None:
    token = _lang_var.set("uz")
    try:
        text = ClaudeStreamingTemplates.truncated_suffix()
        assert "qisqartirildi" in text.lower()
    finally:
        _lang_var.reset(token)
