"""Visa calculation result — output of visa_calculator."""

from dataclasses import dataclass
from datetime import date
from enum import StrEnum

from visa_bot.models.enums import Country


class VisaStatusType(StrEnum):
    """Visa status determined by the calculator."""

    BEZVIS = "bezvis"
    DMS_EXTENSION = "dms_extension"
    OVERSTAY = "overstay"
    DEPORTATION = "deportation"
    RESIDENCE_PERMIT = "residence_permit"
    TRP_GRACE = "trp_grace"
    TRP_OVERSTAY = "trp_overstay"
    HOME = "home"
    NOT_IN_COUNTRY = "not_in_country"


@dataclass(frozen=True, slots=True)
class VisaResult:
    """Visa status calculation result for one country on a given date."""

    country: Country
    status: VisaStatusType
    entry_date: date | None = None
    stay_days: int = 0
    days_available: int = 0
    days_used_in_window: int = 0
    exit_deadline: date | None = None
    expired_date: date | None = None
    overstay_days: int = 0
    extension_end: date | None = None
    grace_deadline: date | None = None
    first_available_day: date | None = None
