"""Bilingual day-month formatter shared by potential + lab."""

from datetime import date

from libs.core.date_format import format_day_month, format_day_month_short
from libs.core.i18n import _lang_var


def test_format_day_month_ru_uz() -> None:
    _lang_var.set("ru")
    assert format_day_month(date(2026, 6, 12), today=date(2026, 6, 1)) == "12 июня"
    _lang_var.set("uz")
    assert format_day_month(date(2026, 6, 12), today=date(2026, 6, 1)) == "12 iyun"


def test_format_day_month_other_year_adds_year() -> None:
    _lang_var.set("ru")
    assert format_day_month(date(2025, 6, 12), today=date(2026, 6, 1)) == "12 июня 2025"


def test_format_day_month_short_ru() -> None:
    _lang_var.set("ru")
    assert (
        format_day_month_short(date(2026, 6, 12), today=date(2026, 6, 1)) == "12 июн."
    )
