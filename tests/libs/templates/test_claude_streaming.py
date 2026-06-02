"""ClaudeStreamingTemplates.classify_error — 6 categories + severity routing."""

from __future__ import annotations

from collections.abc import Iterator

import pytest

from libs.i18n import _lang_var
from libs.templates.claude_streaming import ClaudeStreamingTemplates


@pytest.fixture
def uz_lang() -> Iterator[None]:
    token = _lang_var.set("uz")
    try:
        yield
    finally:
        _lang_var.reset(token)


@pytest.mark.parametrize(
    "error_text, category, severity",
    [
        ("Server overloaded", "server_overloaded", "transient"),
        ("HTTP 503", "server_overloaded", "transient"),
        ("got 529", "server_overloaded", "transient"),
        ("timeout", "timeout", "serious"),
        ("rate limited", "rate_limit", "transient"),
        ("usage limit reached", "credit_limit", "serious"),
        ("credit balance too low", "credit_limit", "serious"),
        ("authentication failed", "auth", "serious"),
        ("invalid api key", "auth", "serious"),
        ("oauth token expired", "auth", "serious"),
        ("missing credential", "auth", "serious"),
        ("segfault gibberish", "unknown", "serious"),
        ("", "unknown", "serious"),
    ],
)
def test_classify_error_categories_and_severity(
    error_text: str, category: str, severity: str
) -> None:
    result = ClaudeStreamingTemplates.classify_error(error_text)
    assert result.category == category
    assert result.severity == severity
    assert result.text  # non-empty banner


def test_usage_limit_resolves_to_credit_not_rate() -> None:
    # Order: #4 (credit/usage limit) is checked before #3 (rate/limit).
    result = ClaudeStreamingTemplates.classify_error("usage limit")
    assert result.category == "credit_limit"


@pytest.mark.parametrize(
    "error_text, category, severity",
    [
        # Anthropic's 529 payload is {"type":"overloaded_error","message":
        # "Overloaded"} — capital O. Keyword matching MUST lowercase first or
        # real overload/timeout/auth errors fall through to "unknown".
        ("Overloaded", "server_overloaded", "transient"),
        ("TIMEOUT", "timeout", "serious"),
        ("Authentication Error", "auth", "serious"),
    ],
)
def test_classify_error_is_case_insensitive(
    error_text: str, category: str, severity: str
) -> None:
    result = ClaudeStreamingTemplates.classify_error(error_text)
    assert result.category == category
    assert result.severity == severity


def test_classify_error_uz_branch(uz_lang: None) -> None:
    _ = uz_lang
    auth = ClaudeStreamingTemplates.classify_error("auth error")
    assert "urinib" in auth.text or "xabar" in auth.text  # Uzbek banner


def test_rate_limit_text_says_later_not_15_minutes() -> None:
    # Design §5: #3 drops the arbitrary "15 минут" → "позже".
    result = ClaudeStreamingTemplates.classify_error("rate limited")
    assert "15" not in result.text
