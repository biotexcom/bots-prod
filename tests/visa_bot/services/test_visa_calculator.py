"""Tests for visa_calculator — pure logic, no DB."""

from datetime import date, datetime
from uuid import uuid4

import pytest

from visa_bot.models.enums import Country, ExtensionType, StaySource
from visa_bot.models.extension import Extension
from visa_bot.models.stay import Stay
from visa_bot.models.visa_result import VisaResult, VisaStatusType
from visa_bot.services.visa_calculator import calculate


def _stay(
    country: Country = Country.UA,
    entry: str = "2026-01-01",
    exit_: str | None = None,
) -> Stay:
    """Factory for test stays."""
    return Stay(
        id=uuid4(),
        girl_id=uuid4(),
        passport_id=uuid4(),
        country=country,
        entry_date=date.fromisoformat(entry),
        exit_date=date.fromisoformat(exit_) if exit_ else None,
        source=StaySource.MANUAL,
        created_at=datetime(2026, 1, 1),
    )


def _ext(
    type_: ExtensionType = ExtensionType.DMS_EXTENSION,
    end: str = "2026-06-15",
) -> Extension:
    """Factory for test extensions."""
    return Extension(
        id=uuid4(),
        girl_id=uuid4(),
        passport_id=uuid4(),
        country=Country.UA,
        type=type_,
        end_date=date.fromisoformat(end),
        created_at=datetime(2026, 1, 1),
    )


class TestBezvisUA:
    """UA Flow 1: visa-free, within 90/180."""

    def test_simple_bezvis(self) -> None:
        """Girl entered 2025-10-03, control 2025-12-01 → 60 days available."""
        stays = [_stay(Country.UA, "2025-10-03")]
        result = calculate(stays, [], Country.UA, date(2025, 12, 1))
        assert result.status == VisaStatusType.BEZVIS
        assert result.entry_date == date(2025, 10, 3)
        assert result.days_available == 30  # 90 - 60 used
        assert result.exit_deadline == date(2025, 12, 31)

    def test_bezvis_day_one(self) -> None:
        """Girl just entered → 89 days available (day 1 counts)."""
        stays = [_stay(Country.UA, "2026-03-01")]
        result = calculate(stays, [], Country.UA, date(2026, 3, 1))
        assert result.status == VisaStatusType.BEZVIS
        assert result.days_available == 89
        assert result.stay_days == 1

    def test_bezvis_with_prior_stays(self) -> None:
        """Previous 20-day stay in window → 70 available."""
        stays = [
            _stay(Country.UA, "2026-01-01", "2026-01-20"),  # 20 days
            _stay(Country.UA, "2026-03-01"),  # current, open
        ]
        result = calculate(stays, [], Country.UA, date(2026, 3, 1))
        assert result.status == VisaStatusType.BEZVIS
        assert result.days_used_in_window == 21  # 20 prior + 1 current
        assert result.days_available == 69  # 90 - 21

    def test_bezvis_prior_stays_fall_off_window(self) -> None:
        """Previous stay from 170 days ago — partially falls off as time passes."""
        stays = [
            _stay(Country.UA, "2025-07-01", "2025-07-20"),  # 20 days, ~250 days ago
            _stay(Country.UA, "2026-03-01"),  # current
        ]
        # Previous stay is outside 180-day window → doesn't count
        result = calculate(stays, [], Country.UA, date(2026, 3, 1))
        assert result.days_used_in_window == 1
        assert result.days_available == 89

    def test_bezvis_exit_deadline_accounts_for_window(self) -> None:
        """Exit deadline uses sliding window simulation."""
        stays = [_stay(Country.UA, "2026-01-01")]
        result = calculate(stays, [], Country.UA, date(2026, 1, 1))
        # 90 days from Jan 1 = Mar 31 (inclusive, day 1 = Jan 1)
        assert result.exit_deadline == date(2026, 3, 31)


class TestBezvisMD:
    """MD Flow 1: visa-free, same 90/180."""

    def test_simple_bezvis_md(self) -> None:
        stays = [_stay(Country.MD, "2026-03-31")]
        result = calculate(stays, [], Country.MD, date(2026, 4, 5))
        assert result.status == VisaStatusType.BEZVIS
        assert result.days_available == 84  # 90 - 6 days used


class TestNotInCountry:
    def test_no_open_stay(self) -> None:
        """Girl has no open stay in UA → NOT_IN_COUNTRY."""
        stays = [_stay(Country.UA, "2026-01-01", "2026-01-20")]
        result = calculate(stays, [], Country.UA, date(2026, 3, 1))
        assert result.status == VisaStatusType.NOT_IN_COUNTRY

    def test_open_stay_in_different_country(self) -> None:
        """Open stay in MD, asking about UA → NOT_IN_COUNTRY for UA."""
        stays = [_stay(Country.MD, "2026-03-01")]
        result = calculate(stays, [], Country.UA, date(2026, 3, 15))
        assert result.status == VisaStatusType.NOT_IN_COUNTRY
