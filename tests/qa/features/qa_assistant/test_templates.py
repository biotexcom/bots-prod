from __future__ import annotations

from libs.i18n import _lang_var
from libs.templates.claude_banners import ClaudeBannerTemplates
from qa.features.qa_assistant.templates import QATemplates


def test_enter_prompt_lists_four_categories_ru() -> None:
    _lang_var.set("ru")
    text = QATemplates.enter_prompt()
    for cat in ("Звонки", "Потенциальные", "Реклама", "Анкета"):
        assert cat in text
    assert "<b>Помощник</b>" in text


def test_enter_prompt_uz_branch() -> None:
    token = _lang_var.set("uz")
    try:
        text = QATemplates.enter_prompt()
        assert "Yordamchi" in text
        assert "Qo'ng'iroqlar" in text
    finally:
        _lang_var.reset(token)


def test_report_strings_present() -> None:
    _lang_var.set("ru")
    assert QATemplates.report_button()
    assert QATemplates.building_report()
    assert QATemplates.empty_report()
    assert QATemplates.report_caption("этот месяц")
    assert QATemplates.report_clarify()


def test_report_strings_uz_branch() -> None:
    token = _lang_var.set("uz")
    try:
        assert "hisobot" in QATemplates.report_button().lower()
        assert QATemplates.building_report() != QATemplates.empty_report()
    finally:
        _lang_var.reset(token)


def test_retry_message_ru() -> None:
    text = ClaudeBannerTemplates.retry_message("3/10")
    assert "3/10" in text
    assert "⏳" in text


def test_retry_message_uz() -> None:
    token = _lang_var.set("uz")
    try:
        text = ClaudeBannerTemplates.retry_message("3/10")
        assert "3/10" in text
        assert "kuting" in text
    finally:
        _lang_var.reset(token)


def test_compacting_message_ru() -> None:
    text = ClaudeBannerTemplates.compacting_message()
    assert "🔄" in text


def test_classify_error_server() -> None:
    assert "⚠️" in ClaudeBannerTemplates.classify_error("unknown error").text


def test_classify_error_timeout() -> None:
    assert "⚠️" in ClaudeBannerTemplates.classify_error("timeout").text


def test_classify_error_limit() -> None:
    assert "⚠️" in ClaudeBannerTemplates.classify_error("rate limit exceeded").text
