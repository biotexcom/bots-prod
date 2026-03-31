"""Tests for VisaResult and VisaStatusType."""

from datetime import date

import pytest

from visa_bot.models.enums import Country
from visa_bot.models.visa_result import VisaResult, VisaStatusType


class TestVisaStatusType:
    def test_all_statuses(self) -> None:
        assert {str(s) for s in VisaStatusType} == {
            "bezvis",
            "dms_extension",
            "overstay",
            "deportation",
            "residence_permit",
            "trp_grace",
            "trp_overstay",
            "home",
            "not_in_country",
        }


class TestVisaResult:
    def test_bezvis(self) -> None:
        r = VisaResult(
            country=Country.UA,
            status=VisaStatusType.BEZVIS,
            entry_date=date(2026, 1, 1),
            stay_days=30,
            days_available=60,
            days_used_in_window=30,
            exit_deadline=date(2026, 3, 31),
        )
        assert r.country == Country.UA
        assert r.status == VisaStatusType.BEZVIS
        assert r.days_available == 60

    def test_defaults(self) -> None:
        r = VisaResult(
            country=Country.UA,
            status=VisaStatusType.NOT_IN_COUNTRY,
        )
        assert r.entry_date is None
        assert r.stay_days == 0
        assert r.overstay_days == 0
        assert r.extension_end is None
        assert r.grace_deadline is None
        assert r.first_available_day is None

    def test_frozen(self) -> None:
        r = VisaResult(country=Country.UA, status=VisaStatusType.BEZVIS)
        with pytest.raises(AttributeError):
            r.status = VisaStatusType.OVERSTAY  # type: ignore[misc]
