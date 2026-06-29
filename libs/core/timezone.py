"""Timezone helpers — the single source of truth for clocks in the monorepo.

Business default is Asia/Tashkent (operator timezone, UTC+5, no DST). Europe/Kyiv
is kept ONLY for the Unitalk telephony API contract. NEVER construct a `ZoneInfo`
inline or call naive `datetime.now()` / `date.today()` in business code — always go
through this module. See `.claude/rules/timezone.md`.
"""

from datetime import date, datetime
from zoneinfo import ZoneInfo

KYIV = ZoneInfo("Europe/Kyiv")
TASHKENT = ZoneInfo("Asia/Tashkent")


def now_kyiv() -> datetime:
    """Current time in Europe/Kyiv (UTC+2 winter / UTC+3 summer). Unitalk API only."""
    return datetime.now(tz=KYIV)


def now_tashkent() -> datetime:
    """Current time in Asia/Tashkent (UTC+5, no DST)."""
    return datetime.now(tz=TASHKENT)


def business_today() -> date:
    """Today's date in the business timezone (Asia/Tashkent).

    Use this instead of `date.today()` so hints and day counters are computed in
    the trainee's actual local day, not server UTC.
    """
    return now_tashkent().date()
