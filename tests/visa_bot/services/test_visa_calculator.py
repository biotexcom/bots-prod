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


class TestOverstayUA:
    """UA Flow 3: bezvis expired → overstay."""

    def test_overstay(self) -> None:
        """Entry 2025-10-03, deadline 2025-12-31, control 2026-01-14 → 14 days overstay."""
        stays = [_stay(Country.UA, "2025-10-03")]
        result = calculate(stays, [], Country.UA, date(2026, 1, 14))
        assert result.status == VisaStatusType.OVERSTAY
        assert result.overstay_days == 14
        assert result.expired_date == date(2025, 12, 31)

    def test_overstay_day_91(self) -> None:
        """Exactly 1 day overstay."""
        stays = [_stay(Country.UA, "2026-01-01")]
        # 90th day = Mar 31. Apr 1 = day 91 = 1 day overstay.
        result = calculate(stays, [], Country.UA, date(2026, 4, 1))
        assert result.status == VisaStatusType.OVERSTAY
        assert result.overstay_days == 1


class TestDeportationUA:
    """UA Flow 4: overstay + deportation order."""

    def test_deportation_active(self) -> None:
        stays = [_stay(Country.UA, "2025-10-03")]
        exts = [_ext(ExtensionType.DEPORTATION, "2026-02-13")]
        result = calculate(stays, exts, Country.UA, date(2026, 1, 14))
        assert result.status == VisaStatusType.DEPORTATION
        assert result.extension_end == date(2026, 2, 13)
        assert result.overstay_days > 0


class TestDmsExtensionUA:
    """UA Flow 2: DMS extension active."""

    def test_dms_active(self) -> None:
        stays = [_stay(Country.UA, "2025-10-03")]
        exts = [_ext(ExtensionType.DMS_EXTENSION, "2026-03-30")]
        result = calculate(stays, exts, Country.UA, date(2026, 2, 28))
        assert result.status == VisaStatusType.DMS_EXTENSION
        assert result.extension_end == date(2026, 3, 30)
        assert result.days_available == 30  # (Mar 30 - Feb 28).days

    def test_dms_expired_overstay(self) -> None:
        """UA Flow 5: DMS expired → overstay."""
        stays = [_stay(Country.UA, "2025-10-03")]
        exts = [_ext(ExtensionType.DMS_EXTENSION, "2026-03-30")]
        result = calculate(stays, exts, Country.UA, date(2026, 4, 13))
        assert result.status == VisaStatusType.OVERSTAY
        assert result.expired_date == date(2026, 3, 30)
        assert result.overstay_days == 14

    def test_dms_expired_with_deportation(self) -> None:
        """UA Flow 6: DMS expired + deportation."""
        stays = [_stay(Country.UA, "2025-10-03")]
        exts = [
            _ext(ExtensionType.DMS_EXTENSION, "2026-03-30"),
            _ext(ExtensionType.DEPORTATION, "2026-04-29"),
        ]
        result = calculate(stays, exts, Country.UA, date(2026, 4, 13))
        assert result.status == VisaStatusType.DEPORTATION
        assert result.extension_end == date(2026, 4, 29)


class TestTrpUA:
    """UA Flows 7-9: Residence permit."""

    def test_trp_active(self) -> None:
        """Flow 7: TRP valid."""
        stays = [_stay(Country.UA, "2025-10-03")]
        exts = [_ext(ExtensionType.RESIDENCE_PERMIT, "2026-12-30")]
        result = calculate(stays, exts, Country.UA, date(2026, 3, 25))
        assert result.status == VisaStatusType.RESIDENCE_PERMIT
        assert result.extension_end == date(2026, 12, 30)
        assert result.days_available == (date(2026, 12, 30) - date(2026, 3, 25)).days

    def test_trp_grace(self) -> None:
        """Flow 8: TRP expired, within 7-day grace."""
        stays = [_stay(Country.UA, "2025-10-03")]
        exts = [_ext(ExtensionType.RESIDENCE_PERMIT, "2026-12-30")]
        result = calculate(stays, exts, Country.UA, date(2027, 1, 3))
        assert result.status == VisaStatusType.TRP_GRACE
        assert result.expired_date == date(2026, 12, 30)
        assert result.grace_deadline == date(2027, 1, 6)
        assert result.days_available == 3

    def test_trp_overstay(self) -> None:
        """Flow 9: TRP + grace both expired."""
        stays = [_stay(Country.UA, "2025-10-03")]
        exts = [_ext(ExtensionType.RESIDENCE_PERMIT, "2026-12-30")]
        result = calculate(stays, exts, Country.UA, date(2027, 1, 11))
        assert result.status == VisaStatusType.TRP_OVERSTAY
        assert result.overstay_days == 5


class TestOverstayMD:
    """MD Flow 2: overstay."""

    def test_md_overstay(self) -> None:
        stays = [_stay(Country.MD, "2026-03-31")]
        result = calculate(stays, [], Country.MD, date(2026, 7, 3))
        assert result.status == VisaStatusType.OVERSTAY
        assert result.overstay_days > 0


class TestHomeUZ:
    """UZ Flows 1-2: at home."""

    def test_home(self) -> None:
        stays = [_stay(Country.UZ, "2026-04-01")]
        result = calculate(stays, [], Country.UZ, date(2026, 5, 16))
        assert result.status == VisaStatusType.HOME
        assert result.stay_days == 46

    def test_not_in_uz(self) -> None:
        stays = [_stay(Country.UA, "2026-03-01")]
        result = calculate(stays, [], Country.UZ, date(2026, 3, 15))
        assert result.status == VisaStatusType.NOT_IN_COUNTRY


class TestCrossCountry:
    """Cross-country availability (e.g., girl in UA, check MD availability)."""

    def test_md_available_from_ua(self) -> None:
        """Girl in UA, no MD stays → full 90 days available in MD."""
        stays = [_stay(Country.UA, "2026-01-01")]
        result = calculate(stays, [], Country.MD, date(2026, 3, 1))
        assert result.status == VisaStatusType.NOT_IN_COUNTRY
        assert result.days_available == 90

    def test_md_exhausted(self) -> None:
        """MD days exhausted → first_available_day set."""
        stays = [
            _stay(Country.MD, "2026-01-01", "2026-03-31"),  # 90 days
        ]
        result = calculate(stays, [], Country.MD, date(2026, 4, 1))
        assert result.status == VisaStatusType.NOT_IN_COUNTRY
        assert result.days_available == 0
        assert result.first_available_day is not None
