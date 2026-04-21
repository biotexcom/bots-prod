"""Business-time helper — Asia/Tashkent is the operator timezone (UTC+5, no DST).

Use `business_today()` instead of `date.today()` in selection code so hints
and day counters are computed in the trainee's actual local day (not server UTC).
"""

from datetime import date, datetime
from zoneinfo import ZoneInfo

BUSINESS_TZ = ZoneInfo("Asia/Tashkent")


def business_today() -> date:
    """Today in BUSINESS_TZ. Use this instead of `date.today()` in selection code."""
    return datetime.now(BUSINESS_TZ).date()
