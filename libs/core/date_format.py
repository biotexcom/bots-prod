"""Bilingual day-month date formatting (RU / UZ), shared across projects.

Avoids `locale.setlocale` (process-wide global state) — uses static maps. The
business clock (`business_today`) supplies the default "this year" reference so a
date in another year gets a year suffix. Used by potential (the pipeline render)
and lab (the board card date).
"""

from __future__ import annotations

from datetime import date
from typing import Final

from libs.core.i18n import _lang_var
from libs.core.timezone import business_today

_MONTH_RU: Final[tuple[str, ...]] = (
    "",
    "января",
    "февраля",
    "марта",
    "апреля",
    "мая",
    "июня",
    "июля",
    "августа",
    "сентября",
    "октября",
    "ноября",
    "декабря",
)
_MONTH_UZ: Final[tuple[str, ...]] = (
    "",
    "yanvar",
    "fevral",
    "mart",
    "aprel",
    "may",
    "iyun",
    "iyul",
    "avgust",
    "sentyabr",
    "oktyabr",
    "noyabr",
    "dekabr",
)
_MONTH_SHORT_RU: Final[tuple[str, ...]] = (
    "",
    "янв.",
    "фев.",
    "мар.",
    "апр.",
    "мая",
    "июн.",
    "июл.",
    "авг.",
    "сен.",
    "окт.",
    "ноя.",
    "дек.",
)
_MONTH_SHORT_UZ: Final[tuple[str, ...]] = (
    "",
    "yan.",
    "fev.",
    "mar.",
    "apr.",
    "may",
    "iyn.",
    "iyl.",
    "avg.",
    "sen.",
    "okt.",
    "noy.",
    "dek.",
)


def format_day_month(d: date, *, today: date | None = None) -> str:
    if today is None:
        today = business_today()
    if _lang_var.get() == "uz":
        base = f"{d.day} {_MONTH_UZ[d.month]}"
        return f"{base} {d.year}" if d.year != today.year else base
    base = f"{d.day} {_MONTH_RU[d.month]}"
    return f"{base} {d.year}" if d.year != today.year else base


def format_day_month_short(d: date, *, today: date | None = None) -> str:
    if today is None:
        today = business_today()
    if _lang_var.get() == "uz":
        base = f"{d.day} {_MONTH_SHORT_UZ[d.month]}"
        return f"{base} {d.year}" if d.year != today.year else base
    base = f"{d.day} {_MONTH_SHORT_RU[d.month]}"
    return f"{base} {d.year}" if d.year != today.year else base
