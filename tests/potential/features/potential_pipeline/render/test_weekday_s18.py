"""S18a — format_day_month year suffix when year != today."""

from datetime import date

import pytest

from libs.i18n import _lang_var
from potential.features.potential_pipeline.render.weekday import format_day_month


@pytest.fixture(autouse=True)
def _reset_lang():
    token = _lang_var.set("ru")
    yield
    _lang_var.reset(token)


def test_same_year_no_suffix() -> None:
    today = date(2026, 5, 6)
    assert format_day_month(date(2026, 5, 12), today=today) == "12 мая"


def test_different_year_past_has_suffix() -> None:
    today = date(2026, 5, 6)
    assert format_day_month(date(2025, 6, 14), today=today) == "14 июня 2025"


def test_different_year_future_has_suffix() -> None:
    today = date(2026, 5, 6)
    assert format_day_month(date(2027, 1, 5), today=today) == "5 января 2027"


def test_uz_same_year() -> None:
    token = _lang_var.set("uz")
    try:
        today = date(2026, 5, 6)
        assert format_day_month(date(2026, 5, 12), today=today) == "12 may"
    finally:
        _lang_var.reset(token)


def test_uz_different_year() -> None:
    token = _lang_var.set("uz")
    try:
        today = date(2026, 5, 6)
        assert format_day_month(date(2025, 6, 14), today=today) == "14 iyun 2025"
    finally:
        _lang_var.reset(token)


def test_no_today_defaults_to_business_today(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "potential.features.potential_pipeline.render.weekday.business_today",
        lambda: date(2026, 5, 6),
    )
    assert format_day_month(date(2026, 5, 12)) == "12 мая"


# --- format_day_month_short (S19a §6) ---

from potential.features.potential_pipeline.render.weekday import format_day_month_short


def test_short_month_may_unchanged() -> None:
    today = date(2026, 5, 6)
    assert format_day_month_short(date(2026, 5, 12), today=today) == "12 мая"


def test_short_month_september_abbreviated() -> None:
    today = date(2026, 9, 15)
    assert format_day_month_short(date(2026, 9, 20), today=today) == "20 сен."


def test_short_month_january_abbreviated() -> None:
    today = date(2026, 1, 10)
    assert format_day_month_short(date(2026, 1, 15), today=today) == "15 янв."


def test_short_month_april_abbreviated() -> None:
    today = date(2026, 5, 6)
    assert format_day_month_short(date(2026, 4, 12), today=today) == "12 апр."


def test_short_month_different_year_has_suffix() -> None:
    today = date(2026, 5, 6)
    assert format_day_month_short(date(2025, 6, 14), today=today) == "14 июн. 2025"


def test_short_month_uz_may_unchanged() -> None:
    token = _lang_var.set("uz")
    try:
        today = date(2026, 5, 6)
        assert format_day_month_short(date(2026, 5, 12), today=today) == "12 may"
    finally:
        _lang_var.reset(token)


def test_short_month_uz_september_abbreviated() -> None:
    token = _lang_var.set("uz")
    try:
        today = date(2026, 9, 15)
        assert format_day_month_short(date(2026, 9, 20), today=today) == "20 sen."
    finally:
        _lang_var.reset(token)


# --- format_relative_suffix (S19b §4) ---

from potential.features.potential_pipeline.render.weekday import format_relative_suffix


def test_relative_suffix_future_5_days() -> None:
    assert format_relative_suffix(5) == "через 5 дн."


def test_relative_suffix_future_1_day() -> None:
    assert format_relative_suffix(1) == "через 1 дн."


def test_relative_suffix_today() -> None:
    assert format_relative_suffix(0) == ""


def test_relative_suffix_overdue_2_days() -> None:
    assert format_relative_suffix(-2) == "⚠️ 2 дн. назад"


def test_relative_suffix_overdue_1_day() -> None:
    assert format_relative_suffix(-1) == "⚠️ 1 дн. назад"


def test_relative_suffix_uz_future() -> None:
    token = _lang_var.set("uz")
    try:
        assert format_relative_suffix(3) == "3 k. keyin"
    finally:
        _lang_var.reset(token)


def test_relative_suffix_uz_overdue() -> None:
    token = _lang_var.set("uz")
    try:
        assert format_relative_suffix(-4) == "⚠️ 4 k. oldin"
    finally:
        _lang_var.reset(token)


def test_relative_suffix_uz_today() -> None:
    token = _lang_var.set("uz")
    try:
        assert format_relative_suffix(0) == ""
    finally:
        _lang_var.reset(token)
