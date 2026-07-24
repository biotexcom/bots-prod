"""ClaudeBannerTemplates.classify_error — 6 categories, all routed to error."""

from __future__ import annotations

from collections.abc import Callable, Iterator

import pytest
import structlog.testing
from hypothesis import given, settings
from hypothesis import strategies as st

from libs.core.i18n import _lang_var
from libs.templates.claude_banners import (
    ClassifiedError,
    ClaudeBannerTemplates,
    log_claude_error,
)


@pytest.fixture
def uz_lang() -> Iterator[None]:
    token = _lang_var.set("uz")
    try:
        yield
    finally:
        _lang_var.reset(token)


@pytest.mark.parametrize(
    "error_text, category",
    [
        ("Server overloaded", "server_overloaded"),
        ("HTTP 503", "server_overloaded"),
        ("got 529", "server_overloaded"),
        ("timeout", "timeout"),
        ("rate limited", "rate_limit"),
        ("usage limit reached", "credit_limit"),
        ("credit balance too low", "credit_limit"),
        ("authentication failed", "auth"),
        ("invalid api key", "auth"),
        ("oauth token expired", "auth"),
        ("missing credential", "auth"),
        ("segfault gibberish", "unknown"),
        ("", "unknown"),
    ],
)
def test_classify_error_categories(error_text: str, category: str) -> None:
    result = ClaudeBannerTemplates.classify_error(error_text)
    assert result.category == category
    assert result.text  # non-empty banner


@pytest.mark.parametrize(
    "error_text, category",
    [
        # Rate-limit-shaped errors keep classifying as rate_limit.
        ("rate limit exceeded", "rate_limit"),
        ("rate_limit_error", "rate_limit"),
        ("ratelimited by upstream", "rate_limit"),
        ("HTTP 429", "rate_limit"),
        # Bare `limit` / bare `rate` are NOT rate limits — they must fall to
        # `unknown` so banner_or() shows the surface's own honest fallback
        # instead of «Лимит запросов исчерпан» (design §2.2).
        ("buffer limit exceeded", "unknown"),
        ("memory limit hit", "unknown"),
        ("transfer rate too low", "unknown"),
    ],
)
def test_rate_limit_requires_rate_limit_shaped_error(
    error_text: str, category: str
) -> None:
    assert ClaudeBannerTemplates.classify_error(error_text).category == category


@pytest.mark.parametrize(
    "error_text, expected_text",
    [
        # Each category must carry ITS OWN banner — a wrong text↔category
        # pairing shows the manager a wrong instruction (e.g. «сервер
        # недоступен» for a rate limit). All 6 construction sites were
        # rewritten when ClassifiedError.of was dropped; this pins the pairs.
        ("authentication failed", ClaudeBannerTemplates.error_auth),
        ("usage limit reached", ClaudeBannerTemplates.error_credit_limit),
        ("Server overloaded", ClaudeBannerTemplates.error_server),
        ("timeout", ClaudeBannerTemplates.error_timeout),
        ("rate limit exceeded", ClaudeBannerTemplates.error_limit),
        ("segfault gibberish", ClaudeBannerTemplates.error_server),
    ],
)
def test_classify_error_text_matches_category_banner(
    error_text: str, expected_text: Callable[[], str]
) -> None:
    assert ClaudeBannerTemplates.classify_error(error_text).text == expected_text()


def test_usage_limit_resolves_to_credit_not_rate() -> None:
    # Order: #4 (credit/usage limit) is checked before #3 (rate/limit).
    result = ClaudeBannerTemplates.classify_error("usage limit")
    assert result.category == "credit_limit"


@pytest.mark.parametrize(
    "error_text, category",
    [
        # Anthropic's 529 payload is {"type":"overloaded_error","message":
        # "Overloaded"} — capital O. Keyword matching MUST lowercase first or
        # real overload/timeout/auth errors fall through to "unknown".
        ("Overloaded", "server_overloaded"),
        ("TIMEOUT", "timeout"),
        ("Authentication Error", "auth"),
    ],
)
def test_classify_error_is_case_insensitive(error_text: str, category: str) -> None:
    result = ClaudeBannerTemplates.classify_error(error_text)
    assert result.category == category


def test_classify_error_uz_branch(uz_lang: None) -> None:
    _ = uz_lang
    auth = ClaudeBannerTemplates.classify_error("auth error")
    assert "urinib" in auth.text or "xabar" in auth.text  # Uzbek banner


def test_rate_limit_text_says_later_not_15_minutes() -> None:
    # Design §5: #3 drops the arbitrary "15 минут" → "позже".
    result = ClaudeBannerTemplates.classify_error("rate limited")
    assert "15" not in result.text


def test_banner_or_unknown_category_uses_fallback() -> None:
    # The surface's own «could not …» wording replaces the generic unknown text.
    classified = ClaudeBannerTemplates.classify_error("segfault gibberish")
    assert classified.banner_or("FALLBACK") == "FALLBACK"


def test_banner_or_known_category_keeps_classified_text() -> None:
    classified = ClaudeBannerTemplates.classify_error("timeout")
    assert classified.banner_or("FALLBACK") == classified.text
    assert classified.banner_or("FALLBACK") != "FALLBACK"


@given(error_text=st.text(max_size=300))
@settings(max_examples=100)
def test_classify_error_is_total(error_text: str) -> None:
    """For ANY raw error text (the classifier sees process/SDK output it does
    not control): never raises, category is one of the 6 known values, text is
    a non-empty banner."""
    result = ClaudeBannerTemplates.classify_error(error_text)
    assert result.category in {
        "server_overloaded",
        "timeout",
        "rate_limit",
        "credit_limit",
        "auth",
        "unknown",
    }
    assert result.text


@given(error_text=st.text(alphabet=st.characters(max_codepoint=127), max_size=300))
@settings(max_examples=100)
def test_classify_error_ascii_case_insensitive(error_text: str) -> None:
    """Casing never changes the verdict for ASCII text (real SDK/process errors
    are ASCII; full-Unicode case folding can manufacture keywords — e.g.
    dotless `ı`.upper() == `I` — so the property is scoped to ASCII)."""
    assert (
        ClaudeBannerTemplates.classify_error(error_text.upper()).category
        == ClaudeBannerTemplates.classify_error(error_text).category
    )


def test_classified_error_has_no_of_constructor() -> None:
    # The vestigial second constructor existed only to derive `severity`
    # (deleted in claude-sdk-memory). One spelling of construction only.
    assert not hasattr(ClassifiedError, "of")


def test_classified_error_has_no_severity_field() -> None:
    classified = ClaudeBannerTemplates.classify_error("overloaded")
    assert not hasattr(classified, "severity")


def test_log_claude_error_always_logs_error_level() -> None:
    # Design §2.5: the transient/serious split is removed — EVERY category goes
    # to logger.error so TelegramErrorHandler forwards it to the error topic.
    for text in (
        "overloaded",
        "timeout",
        "rate limited",
        "usage limit",
        "auth failed",
        "garbage",
    ):
        classified = ClaudeBannerTemplates.classify_error(text)
        with structlog.testing.capture_logs() as logs:
            log_claude_error(classified, "x_event", tid=1)
        assert logs[0]["log_level"] == "error", classified.category


def test_no_direct_classified_text_banner_reads_in_surfaces() -> None:
    # Drift-lock: for the `unknown` category classify_error pre-fills `.text`
    # with the generic server banner, so a direct `.text` read silently
    # violates the "unknown shows the SURFACE's own fallback" rule — it
    # drifted exactly that way once (translate-error branch, found in review).
    # Every user-facing banner must go through banner_or(<surface fallback>).
    from pathlib import Path

    surfaces = (
        Path("apps/potential/flows/text_input_cli.py"),
        Path("apps/qa/features/qa_assistant/handlers/handler.py"),
    )
    for src in surfaces:
        assert "classified.text" not in src.read_text(), src


def test_timed_out_phrasing_classifies_as_timeout() -> None:
    """F2-10: an SDK-style «Request timed out» must fire the dedicated
    «⚠️ Claude не ответил.» banner, not the generic fallback (DM surfaces)."""
    assert (
        ClaudeBannerTemplates.classify_error("Request timed out").category == "timeout"
    )
