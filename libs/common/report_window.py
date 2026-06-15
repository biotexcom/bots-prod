"""Fixed report windows in Asia/Tashkent. Shared by every report tool
(Потенциальные now, Обзвон in MCP2). NEVER a naive clock — boundaries come from
libs/common/timezone (see .claude/rules/timezone.md). The clock is reached via the
`timezone` module (not a direct import) so tests can patch the single shared clock."""

from __future__ import annotations

import calendar
from datetime import date, timedelta
from typing import Literal

from libs.common import timezone

type WindowKind = Literal[
    "today", "yesterday", "last_7d", "last_14d", "this_month", "last_month"
]

WINDOW_KINDS: tuple[WindowKind, ...] = (
    "today",
    "yesterday",
    "last_7d",
    "last_14d",
    "this_month",
    "last_month",
)

# A free-text window may not start more than this far past today.
_FUTURE_GRACE_DAYS: int = 1


def report_window(kind: WindowKind) -> tuple[date, date]:
    """Inclusive (start, end) for a fixed window, in Tashkent business time.
    `end` is the fold "as of" date (statuses computed as of window end)."""
    today = timezone.business_today()
    match kind:
        case "today":
            return today, today
        case "yesterday":
            y = today - timedelta(days=1)
            return y, y
        case "last_7d":
            return today - timedelta(days=6), today
        case "last_14d":
            return today - timedelta(days=13), today
        case "this_month":
            return today.replace(day=1), today
        case "last_month":
            first_this = today.replace(day=1)
            last_prev = first_this - timedelta(days=1)
            return last_prev.replace(day=1), last_prev


def month_last_day(year: int, month: int) -> date:
    return date(year, month, calendar.monthrange(year, month)[1])


def validate_window(start: date, end: date) -> None:
    """Guard a free-text (Claude-parsed) window. Raises ValueError on a
    reversed or absurd-future range so the tool asks to clarify."""
    if start > end:
        raise ValueError(f"window start {start} is after end {end}")
    today = timezone.business_today()
    if start > today + timedelta(days=_FUTURE_GRACE_DAYS):
        raise ValueError(f"window start {start} is in the future")
