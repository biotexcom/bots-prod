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
