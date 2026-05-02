"""Phase S13 sub-scope D — banner string for 3 LLM failure categories × 2 langs."""

from __future__ import annotations

import pytest

from libs.i18n import _lang_var
from potential.features.potential_pipeline.render.llm_error_banner import (
    format_llm_error_banner,
)


@pytest.mark.parametrize(
    ("category", "lang", "expected_emoji"),
    [
        ("transient", "ru", "🔴"),
        ("transient", "uz", "🔴"),
        ("system", "ru", "🚫"),
        ("system", "uz", "🚫"),
        ("content", "ru", "⚠️"),
        ("content", "uz", "⚠️"),
    ],
)
def test_format_llm_error_banner_emoji_per_category(
    category: str,
    lang: str,
    expected_emoji: str,
) -> None:
    _lang_var.set(lang)
    out = format_llm_error_banner(category)  # type: ignore[arg-type]
    assert out.startswith("\n\n")
    assert expected_emoji in out


def test_transient_banner_ru_text() -> None:
    _lang_var.set("ru")
    assert "перегружен" in format_llm_error_banner("transient")


def test_transient_banner_uz_text() -> None:
    _lang_var.set("uz")
    assert "yuklangan" in format_llm_error_banner("transient")


def test_system_banner_ru_text() -> None:
    _lang_var.set("ru")
    assert "администратор" in format_llm_error_banner("system")


def test_system_banner_uz_text() -> None:
    _lang_var.set("uz")
    assert "administrator" in format_llm_error_banner("system")


def test_content_banner_ru_text() -> None:
    _lang_var.set("ru")
    assert "переформулируй" in format_llm_error_banner("content")


def test_content_banner_uz_text() -> None:
    _lang_var.set("uz")
    assert "qayta yozing" in format_llm_error_banner("content")


def test_leading_double_newline_for_clean_concat() -> None:
    """Caller can `body + banner` without extra whitespace logic."""
    _lang_var.set("ru")
    out = format_llm_error_banner("transient")
    assert out.startswith("\n\n")
