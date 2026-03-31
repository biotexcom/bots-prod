"""Visa calculator — pure functions for 90/180 sliding window calculation.

All functions are stateless. No DB access. Takes model data as input.
"""

from datetime import date, timedelta

import structlog

from visa_bot.models.enums import Country, ExtensionType
from visa_bot.models.extension import Extension
from visa_bot.models.stay import Stay
from visa_bot.models.visa_result import VisaResult, VisaStatusType

logger = structlog.get_logger(__name__)

_BEZVIS_LIMIT = 90
_WINDOW_DAYS = 180
_TRP_GRACE_DAYS = 7


def calculate(
    stays: list[Stay],
    extensions: list[Extension],
    country: Country,
    control_date: date,
) -> VisaResult:
    """Calculate visa status for a girl in a specific country.

    Args:
        stays: All stays for the girl (all countries).
        extensions: All extensions for the girl.
        country: Country to calculate for.
        control_date: Date to calculate status on (usually today).

    Returns:
        VisaResult with status, dates, and day counts.
    """
    if country == Country.UZ:
        return _calc_home(stays, control_date)

    current_stay = _find_current_stay(stays, country)
    if not current_stay:
        return _calc_not_in_country(stays, extensions, country, control_date)

    entry = current_stay.entry_date
    stay_days = (control_date - entry).days + 1

    # Check TRP (highest priority)
    trp = _find_latest_by_type(extensions, ExtensionType.RESIDENCE_PERMIT)
    if trp:
        return _calc_trp(country, entry, stay_days, trp, control_date)

    # Check deportation
    deportation = _find_latest_by_type(extensions, ExtensionType.DEPORTATION)

    # Check DMS extension
    dms = _find_latest_by_type(extensions, ExtensionType.DMS_EXTENSION)
    if dms:
        return _calc_dms(
            stays,
            extensions,
            country,
            entry,
            stay_days,
            dms,
            deportation,
            control_date,
        )

    # Pure bezvis
    return _calc_bezvis(
        stays,
        extensions,
        country,
        entry,
        stay_days,
        deportation,
        control_date,
    )


# --- Internal helpers ---


def _find_current_stay(stays: list[Stay], country: Country) -> Stay | None:
    """Find the open stay (no exit_date) in the given country."""
    for stay in stays:
        if stay.country == country and stay.exit_date is None:
            return stay
    return None


def _find_latest_by_type(
    extensions: list[Extension], ext_type: ExtensionType
) -> Extension | None:
    """Find the latest extension of a given type."""
    matches = [e for e in extensions if e.type == ext_type]
    if not matches:
        return None
    return max(matches, key=lambda e: e.end_date)


def _calc_days_in_window(
    stays: list[Stay],
    country: Country,
    control_date: date,
    trp_periods: list[tuple[date, date]] | None = None,
) -> int:
    """Count days spent in country within the 180-day sliding window.

    Days covered by an active TRP (residence_permit) are EXCLUDED
    from the count per spec: TRP days do NOT count toward 180-day window.
    """
    window_start = control_date - timedelta(days=_WINDOW_DAYS - 1)
    total = 0
    for stay in stays:
        if stay.country != country:
            continue
        entry = max(stay.entry_date, window_start)
        exit_ = min(stay.exit_date or control_date, control_date)
        if entry > exit_:
            continue
        days = (exit_ - entry).days + 1
        # Subtract TRP-covered days within this stay period
        for trp_start, trp_end in trp_periods or ():
            ov_start = max(entry, trp_start)
            ov_end = min(exit_, trp_end)
            if ov_start <= ov_end:
                days -= (ov_end - ov_start).days + 1
        total += max(0, days)
    return total


def _get_trp_periods(extensions: list[Extension]) -> list[tuple[date, date]]:
    """Extract TRP active periods from extensions.

    Uses created_at.date() as TRP start
    (approximation -- TRP has no explicit start_date).
    """
    return [
        (ext.created_at.date(), ext.end_date)
        for ext in extensions
        if ext.type == ExtensionType.RESIDENCE_PERMIT
    ]


def _calc_bezvis_deadline(
    stays: list[Stay],
    country: Country,
    current_entry: date,
) -> date:
    """Find the last legal day for the current stay under 90/180.

    Simulates day-by-day sliding window to account for old stays
    falling off the window boundary.
    """
    closed_same = [s for s in stays if s.country == country and s.exit_date is not None]
    for day_offset in range(_WINDOW_DAYS):
        test_date = current_entry + timedelta(days=day_offset)
        window_start = test_date - timedelta(days=_WINDOW_DAYS - 1)

        total = 0
        for s in closed_same:
            assert s.exit_date is not None  # filtered above
            e = max(s.entry_date, window_start)
            x = min(s.exit_date, test_date)
            if e <= x:
                total += (x - e).days + 1

        # Current open stay
        e = max(current_entry, window_start)
        total += (test_date - e).days + 1

        if total >= _BEZVIS_LIMIT:
            return test_date
    return current_entry + timedelta(days=_BEZVIS_LIMIT - 1)


def _calc_first_available(
    stays: list[Stay],
    country: Country,
    control_date: date,
    trp_periods: list[tuple[date, date]] | None = None,
) -> date | None:
    """Find first future date when girl can enter (days_used < 90).

    Returns None if she can already enter today.
    """
    days_used = _calc_days_in_window(stays, country, control_date, trp_periods)
    if days_used < _BEZVIS_LIMIT:
        return None
    for offset in range(1, _WINDOW_DAYS + 1):
        test_date = control_date + timedelta(days=offset)
        if _calc_days_in_window(stays, country, test_date, trp_periods) < _BEZVIS_LIMIT:
            return test_date
    return control_date + timedelta(days=_WINDOW_DAYS)


# --- Status calculators ---


def _calc_bezvis(
    stays: list[Stay],
    extensions: list[Extension],
    country: Country,
    entry: date,
    stay_days: int,
    deportation: Extension | None,
    control_date: date,
) -> VisaResult:
    """Calculate bezvis status (no extension active)."""
    trp_periods = _get_trp_periods(extensions)
    days_used = _calc_days_in_window(stays, country, control_date, trp_periods)
    days_available = _BEZVIS_LIMIT - days_used
    deadline = _calc_bezvis_deadline(stays, country, entry)

    if days_available > 0:
        return VisaResult(
            country=country,
            status=VisaStatusType.BEZVIS,
            entry_date=entry,
            stay_days=stay_days,
            days_available=days_available,
            days_used_in_window=days_used,
            exit_deadline=deadline,
        )

    # Overstay
    overstay_days = (control_date - deadline).days
    if deportation and control_date <= deportation.end_date:
        return VisaResult(
            country=country,
            status=VisaStatusType.DEPORTATION,
            entry_date=entry,
            stay_days=stay_days,
            days_available=0,
            days_used_in_window=days_used,
            expired_date=deadline,
            overstay_days=overstay_days,
            extension_end=deportation.end_date,
        )

    return VisaResult(
        country=country,
        status=VisaStatusType.OVERSTAY,
        entry_date=entry,
        stay_days=stay_days,
        days_available=0,
        days_used_in_window=days_used,
        expired_date=deadline,
        overstay_days=overstay_days,
    )


def _calc_dms(
    stays: list[Stay],
    extensions: list[Extension],
    country: Country,
    entry: date,
    stay_days: int,
    dms: Extension,
    deportation: Extension | None,
    control_date: date,
) -> VisaResult:
    """Calculate DMS extension status."""
    trp_periods = _get_trp_periods(extensions)
    days_used = _calc_days_in_window(stays, country, control_date, trp_periods)

    if control_date <= dms.end_date:
        # Extension still active
        return VisaResult(
            country=country,
            status=VisaStatusType.DMS_EXTENSION,
            entry_date=entry,
            stay_days=stay_days,
            days_available=(dms.end_date - control_date).days,
            days_used_in_window=days_used,
            exit_deadline=dms.end_date,
            extension_end=dms.end_date,
        )

    # Extension expired → overstay
    overstay_days = (control_date - dms.end_date).days
    if deportation and control_date <= deportation.end_date:
        return VisaResult(
            country=country,
            status=VisaStatusType.DEPORTATION,
            entry_date=entry,
            stay_days=stay_days,
            days_available=0,
            days_used_in_window=days_used,
            expired_date=dms.end_date,
            overstay_days=overstay_days,
            extension_end=deportation.end_date,
        )

    return VisaResult(
        country=country,
        status=VisaStatusType.OVERSTAY,
        entry_date=entry,
        stay_days=stay_days,
        days_available=0,
        days_used_in_window=days_used,
        expired_date=dms.end_date,
        overstay_days=overstay_days,
    )


def _calc_trp(
    country: Country,
    entry: date,
    stay_days: int,
    trp: Extension,
    control_date: date,
) -> VisaResult:
    """Calculate TRP (residence permit) status."""
    grace = trp.end_date + timedelta(days=_TRP_GRACE_DAYS)

    if control_date <= trp.end_date:
        return VisaResult(
            country=country,
            status=VisaStatusType.RESIDENCE_PERMIT,
            entry_date=entry,
            stay_days=stay_days,
            days_available=(trp.end_date - control_date).days,
            exit_deadline=trp.end_date,
            extension_end=trp.end_date,
            grace_deadline=grace,
        )

    if control_date <= grace:
        return VisaResult(
            country=country,
            status=VisaStatusType.TRP_GRACE,
            entry_date=entry,
            stay_days=stay_days,
            days_available=(grace - control_date).days,
            exit_deadline=grace,
            expired_date=trp.end_date,
            extension_end=trp.end_date,
            grace_deadline=grace,
        )

    return VisaResult(
        country=country,
        status=VisaStatusType.TRP_OVERSTAY,
        entry_date=entry,
        stay_days=stay_days,
        days_available=0,
        expired_date=trp.end_date,
        overstay_days=(control_date - grace).days,
        extension_end=trp.end_date,
        grace_deadline=grace,
    )


def _calc_home(stays: list[Stay], control_date: date) -> VisaResult:
    """Calculate UZ home status — just counting days at home."""
    current = _find_current_stay(stays, Country.UZ)
    if not current:
        return VisaResult(
            country=Country.UZ,
            status=VisaStatusType.NOT_IN_COUNTRY,
        )
    stay_days = (control_date - current.entry_date).days + 1
    return VisaResult(
        country=Country.UZ,
        status=VisaStatusType.HOME,
        entry_date=current.entry_date,
        stay_days=stay_days,
    )


def _calc_not_in_country(
    stays: list[Stay],
    extensions: list[Extension],
    country: Country,
    control_date: date,
) -> VisaResult:
    """Girl is not currently in this country — provide planning data."""
    trp_periods = _get_trp_periods(extensions)
    days_used = _calc_days_in_window(stays, country, control_date, trp_periods)
    days_available = max(0, _BEZVIS_LIMIT - days_used)
    first_available = _calc_first_available(
        stays,
        country,
        control_date,
        trp_periods,
    )

    return VisaResult(
        country=country,
        status=VisaStatusType.NOT_IN_COUNTRY,
        days_available=days_available,
        days_used_in_window=days_used,
        first_available_day=first_available,
    )
