"""Bilingual day-month formatter shared by potential + lab."""

from datetime import date

from libs.core.date_format import (
    format_day_month,
    format_day_month_short,
    format_day_month_year,
)
from libs.core.i18n import _lang_var


def test_format_day_month_ru_uz() -> None:
    _lang_var.set("ru")
    assert format_day_month(date(2026, 6, 12), today=date(2026, 6, 1)) == "12 июня"
    _lang_var.set("uz")
    assert format_day_month(date(2026, 6, 12), today=date(2026, 6, 1)) == "12 iyun"


def test_format_day_month_other_year_adds_year() -> None:
    _lang_var.set("ru")
    assert format_day_month(date(2025, 6, 12), today=date(2026, 6, 1)) == "12 июня 2025"


def test_format_day_month_year_ru_uz() -> None:
    _lang_var.set("ru")
    assert format_day_month_year(date(2026, 7, 28)) == "28 июля 2026"
    _lang_var.set("uz")
    assert format_day_month_year(date(2026, 7, 28)) == "28 iyul 2026"


def test_format_day_month_year_keeps_the_year_in_the_current_year() -> None:
    # The difference from format_day_month: the year is unconditional, so a
    # history line never depends on when it is read (LOCKED §12).
    _lang_var.set("ru")
    assert format_day_month_year(date(2026, 6, 12)) == "12 июня 2026"
    assert format_day_month(date(2026, 6, 12), today=date(2026, 6, 1)) == "12 июня"


def test_format_day_month_short_ru() -> None:
    _lang_var.set("ru")
    assert (
        format_day_month_short(date(2026, 6, 12), today=date(2026, 6, 1)) == "12 июн."
    )
