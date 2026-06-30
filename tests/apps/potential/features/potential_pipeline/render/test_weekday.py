"""Phase S11 — weekday_short + header_date_phrase bilingual."""

from __future__ import annotations

from datetime import date

import pytest

from apps.potential.features.potential_pipeline.render.weekday import (
    format_relative_suffix,
    header_date_phrase,
    weekday_short,
)
from libs.core.i18n import _lang_var


@pytest.fixture(autouse=True)
def _reset_lang() -> None:
    _lang_var.set("ru")


@pytest.mark.parametrize(
    ("d", "expected"),
    [
        (date(2026, 4, 27), "Пн"),
        (date(2026, 4, 28), "Вт"),
        (date(2026, 5, 3), "Вс"),
    ],
)
def test_weekday_short_ru(d: date, expected: str) -> None:
    assert weekday_short(d) == expected


def test_weekday_short_uz() -> None:
    _lang_var.set("uz")
    assert weekday_short(date(2026, 4, 27)) == "Dush"


def test_header_date_phrase_ru() -> None:
    assert header_date_phrase(date(2026, 4, 27)) == "🗓 Пн, 27 апреля"


def test_header_date_phrase_uz() -> None:
    _lang_var.set("uz")
    assert header_date_phrase(date(2026, 4, 27)) == "🗓 Dush, 27 aprel"


def test_relative_suffix_overdue_no_warn() -> None:
    result = format_relative_suffix(-3, warn=False)
    assert "⚠️" not in result
    assert "3" in result
    assert "назад" in result


def test_relative_suffix_overdue_default_warn() -> None:
    result = format_relative_suffix(-3)
    assert "⚠️" in result
