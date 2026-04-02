"""Timezone helpers — Kyiv and Tashkent."""

from datetime import datetime
from zoneinfo import ZoneInfo

KYIV = ZoneInfo("Europe/Kyiv")
TASHKENT = ZoneInfo("Asia/Tashkent")


def now_kyiv() -> datetime:
    """Current time in Europe/Kyiv (UTC+2 winter / UTC+3 summer)."""
    return datetime.now(tz=KYIV)


def now_tashkent() -> datetime:
    """Current time in Asia/Tashkent (UTC+5, no DST)."""
    return datetime.now(tz=TASHKENT)
