"""The CALENDAR strip handed to the normalizer brain, and the weekday seatbelt.

The strip prints TODAY plus a two-week grid (each day with its weekday) so the
brain resolves a named weekday by LOOKUP on the grid, never by arithmetic —
where an off-by-one once put a girl a day late. `weekday_mismatch` is the
deterministic guard on the confirm: it refuses a date that disagrees with a
weekday the manager actually named.
"""

from __future__ import annotations

import re
from datetime import date, timedelta

from libs.core.timezone import business_today

_WEEKDAYS_FULL_RU: tuple[str, ...] = (
    "понедельник",
    "вторник",
    "среда",
    "четверг",
    "пятница",
    "суббота",
    "воскресенье",
)
_WEEKDAYS_ABBR_RU: tuple[str, ...] = ("пн", "вт", "ср", "чт", "пт", "сб", "вс")
_WEEKDAYS_EN: tuple[str, ...] = (
    "Monday",
    "Tuesday",
    "Wednesday",
    "Thursday",
    "Friday",
    "Saturday",
    "Sunday",
)

# Named-weekday detector: full RU names + common inflections + abbreviations,
# each mapped to its Monday=0 weekday index. Case-insensitive, word-boundary.
_WEEKDAY_WORDS: tuple[tuple[str, int], ...] = (
    (r"понедельник|пн", 0),
    (r"вторник|вт", 1),
    (r"сред(?:а|у|е)|ср", 2),
    (r"четверг|чт", 3),
    (r"пятниц(?:а|у|е)|пт", 4),
    (r"суббот(?:а|у|е)|сб", 5),
    (r"воскресень(?:е|я)|вс", 6),
)
_WEEKDAY_RES: tuple[tuple[re.Pattern[str], int], ...] = tuple(
    (re.compile(rf"\b(?:{pat})\b", re.IGNORECASE), idx) for pat, idx in _WEEKDAY_WORDS
)


def _week_line(monday: date, label: str) -> str:
    days = " · ".join(
        f"{_WEEKDAYS_ABBR_RU[i]} {(monday + timedelta(days=i)).day}" for i in range(7)
    )
    return f"{label} — {days}"


def calendar_strip(today: date | None = None) -> str:
    """The two-week strip for the brain's STATE. Opens on the Monday of TODAY's
    week; the clock defaults to `business_today()` (Asia/Tashkent)."""
    today = today or business_today()
    this_monday = today - timedelta(days=today.weekday())
    next_monday = this_monday + timedelta(days=7)
    return (
        f"TODAY: {today.isoformat()} ({_WEEKDAYS_FULL_RU[today.weekday()]})\n"
        f"CALENDAR: {_week_line(this_monday, 'эта неделя')}\n"
        f"          {_week_line(next_monday, 'следующая')}"
    )


def weekday_mismatch(input_text: str, iso_date: str) -> str | None:
    """Seatbelt: if the manager named a weekday that disagrees with `iso_date`,
    return a short English directive naming the clash; else None. None also when
    the input names no weekday or `iso_date` is unparseable. Naming two weekdays
    («не в пятницу, а в субботу») flags whenever either clashes — the accepted
    G6 false positive that costs one extra confirm turn."""
    try:
        picked = date.fromisoformat(iso_date)
    except ValueError:
        return None
    picked_wd = picked.weekday()
    for rx, idx in _WEEKDAY_RES:
        if idx != picked_wd and rx.search(input_text):
            return (
                f"{iso_date} is {_WEEKDAYS_EN[picked_wd]}, but the input names "
                f"{_WEEKDAYS_EN[idx]} — re-read the CALENDAR strip and fix the date"
            )
    return None
