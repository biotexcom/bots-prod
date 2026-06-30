"""Phase S11 — relative_date_phrase bilingual + days_word."""

from __future__ import annotations

import pytest
from hypothesis import given
from hypothesis import strategies as st

from apps.potential.features.potential_pipeline.render.relative_date import (
    days_word,
    relative_date_phrase,
)
from libs.core.i18n import _lang_var


@pytest.fixture(autouse=True)
def _reset_lang() -> None:
    _lang_var.set("ru")


@pytest.mark.parametrize(
    ("offset", "expected_ru"),
    [
        (-14, "14 дней назад"),
        (-7, "7 дней назад"),
        (-3, "3 дня назад"),
        (-1, "1 день назад"),
        (0, "сегодня"),
        (1, "завтра"),
        (3, "через 3 дня"),
        (7, "через 7 дней"),
    ],
)
def test_relative_date_phrase_ru(offset: int, expected_ru: str) -> None:
    assert relative_date_phrase(offset) == expected_ru


@pytest.mark.parametrize(
    ("offset", "expected_uz"),
    [
        (-14, "14 kun oldin"),
        (0, "bugun"),
        (1, "ertaga"),
        (3, "3 kundan keyin"),
    ],
)
def test_relative_date_phrase_uz(offset: int, expected_uz: str) -> None:
    _lang_var.set("uz")
    assert relative_date_phrase(offset) == expected_uz


def test_days_word_ru_grammar() -> None:
    assert days_word(1) == "день"
    assert days_word(2) == "дня"
    assert days_word(5) == "дней"


@given(offset=st.integers(min_value=-365, max_value=365))
def test_relative_date_phrase_property_non_empty_and_includes_count(
    offset: int,
) -> None:
    """Any int days_offset → non-empty bilingual string. For |offset| > 1
    the absolute count appears in the phrase (off-by-one guard)."""
    out = relative_date_phrase(offset)
    assert out, f"empty phrase for offset={offset}"
    if abs(offset) > 1:
        assert str(abs(offset)) in out, f"count {abs(offset)} missing from {out!r}"
