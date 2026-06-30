"""S18a — format_list_name returns full name (no abbreviation)."""

from apps.potential.features.potential_pipeline.render.name_format import (
    format_list_name,
)
from libs.core.i18n import _lang_var


def test_full_name_returned_verbatim() -> None:
    assert format_list_name("Дилнора Ахмедова") == "Дилнора Ахмедова"


def test_three_word_name_no_abbreviation() -> None:
    full = "Камила Исраилова Каримовна"
    assert format_list_name(full) == full


def test_single_word_name() -> None:
    assert format_list_name("Шахноза") == "Шахноза"


def test_none_returns_bilingual_fallback_ru() -> None:
    token = _lang_var.set("ru")
    try:
        assert format_list_name(None) == "без имени"
    finally:
        _lang_var.reset(token)


def test_none_returns_bilingual_fallback_uz() -> None:
    token = _lang_var.set("uz")
    try:
        assert format_list_name(None) == "ismsiz"
    finally:
        _lang_var.reset(token)


def test_empty_string_returns_fallback() -> None:
    token = _lang_var.set("ru")
    try:
        assert format_list_name("") == "без имени"
    finally:
        _lang_var.reset(token)


def test_whitespace_only_returns_fallback() -> None:
    token = _lang_var.set("ru")
    try:
        assert format_list_name("   ") == "без имени"
    finally:
        _lang_var.reset(token)
