"""Tests for visa_bot date utilities."""

from datetime import date

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from visa_bot.common.date_utils import (
    format_date_full_ru,
    format_date_ru,
    parse_date,
    today_for_country,
)
from visa_bot.models.enums import Country


class TestParseDate:
    def test_valid_date(self) -> None:
        assert parse_date("25.03.2026") == date(2026, 3, 25)

    def test_leading_zeros(self) -> None:
        assert parse_date("01.01.2026") == date(2026, 1, 1)

    def test_strips_whitespace(self) -> None:
        assert parse_date("  25.03.2026  ") == date(2026, 3, 25)

    def test_invalid_format_raises_value_error(self) -> None:
        with pytest.raises(ValueError):
            parse_date("2026-03-25")

    def test_empty_string_raises_value_error(self) -> None:
        with pytest.raises(ValueError):
            parse_date("")

    def test_nonsense_raises_value_error(self) -> None:
        with pytest.raises(ValueError):
            parse_date("not-a-date")

    def test_invalid_day_raises_value_error(self) -> None:
        with pytest.raises(ValueError):
            parse_date("32.01.2026")


class TestFormatDateRu:
    @pytest.mark.parametrize(
        ("d", "expected"),
        [
            (date(2026, 1, 15), "15 янв"),
            (date(2026, 2, 1), "1 фев"),
            (date(2026, 3, 25), "25 мар"),
            (date(2026, 4, 10), "10 апр"),
            (date(2026, 5, 5), "5 май"),
            (date(2026, 6, 30), "30 июн"),
            (date(2026, 7, 4), "4 июл"),
            (date(2026, 8, 20), "20 авг"),
            (date(2026, 9, 9), "9 сен"),
            (date(2026, 10, 31), "31 окт"),
            (date(2026, 11, 11), "11 ноя"),
            (date(2026, 12, 25), "25 дек"),
        ],
    )
    def test_all_months(self, d: date, expected: str) -> None:
        assert format_date_ru(d) == expected


class TestTodayForCountry:
    def test_returns_date(self) -> None:
        for country in Country:
            result = today_for_country(country)
            assert isinstance(result, date)


class TestFormatDateFullRu:
    @pytest.mark.parametrize(
        ("d", "expected"),
        [
            (date(1990, 7, 29), "29 Июл 1990"),
            (date(2034, 1, 16), "16 Янв 2034"),
            (date(2026, 12, 1), "1 Дек 2026"),
            (date(2000, 3, 5), "5 Мар 2000"),
        ],
    )
    def test_format_date_full_ru(self, d: date, expected: str) -> None:
        assert format_date_full_ru(d) == expected


class TestHypothesisDateUtils:
    @given(d=st.dates(min_value=date(2000, 1, 1), max_value=date(2099, 12, 31)))
    @settings(max_examples=50)
    def test_format_starts_with_day(self, d: date) -> None:
        result = format_date_ru(d)
        assert result.startswith(str(d.day))

    @given(d=st.dates(min_value=date(2000, 1, 1), max_value=date(2099, 12, 31)))
    @settings(max_examples=50)
    def test_parse_roundtrip(self, d: date) -> None:
        formatted = f"{d.day:02d}.{d.month:02d}.{d.year}"
        assert parse_date(formatted) == d
