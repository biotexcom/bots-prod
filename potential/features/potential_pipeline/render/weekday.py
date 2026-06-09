"""Phase S11 — bilingual weekday short names + header date phrase.

Avoids `locale.setlocale` (process-wide global state) — uses two static maps.
"""

from __future__ import annotations

from datetime import date
from typing import Final

from libs.common.timezone import business_today
from libs.i18n import _lang_var, _t

_DOW_RU: Final[tuple[str, ...]] = ("Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс")
_DOW_UZ: Final[tuple[str, ...]] = ("Dush", "Sesh", "Chor", "Pay", "Juma", "Shan", "Yak")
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


def weekday_short(d: date) -> str:
    idx = d.weekday()
    return _DOW_UZ[idx] if _lang_var.get() == "uz" else _DOW_RU[idx]


def header_date_phrase(today: date) -> str:
    dow = weekday_short(today)
    return _t(
        ru=f"🗓 {dow}, {today.day} {_MONTH_RU[today.month]}",
        uz=f"🗓 {dow}, {today.day} {_MONTH_UZ[today.month]}",
    )


def format_day_month(d: date, *, today: date | None = None) -> str:
    if today is None:
        today = business_today()
    if _lang_var.get() == "uz":
        base = f"{d.day} {_MONTH_UZ[d.month]}"
        return f"{base} {d.year}" if d.year != today.year else base
    base = f"{d.day} {_MONTH_RU[d.month]}"
    return f"{base} {d.year}" if d.year != today.year else base


def format_relative_suffix(days_delta: int, *, warn: bool = True) -> str:
    if days_delta == 0:
        return ""
    if days_delta > 0:
        return _t(ru=f"через {days_delta} дн.", uz=f"{days_delta} k. keyin")
    n = -days_delta
    if warn:
        return _t(ru=f"⚠️ {n} дн. назад", uz=f"⚠️ {n} k. oldin")
    return _t(ru=f"{n} дн. назад", uz=f"{n} k. oldin")


def format_day_month_short(d: date, *, today: date | None = None) -> str:
    if today is None:
        today = business_today()
    if _lang_var.get() == "uz":
        base = f"{d.day} {_MONTH_SHORT_UZ[d.month]}"
        return f"{base} {d.year}" if d.year != today.year else base
    base = f"{d.day} {_MONTH_SHORT_RU[d.month]}"
    return f"{base} {d.year}" if d.year != today.year else base


def format_date_with_relative(
    emoji: str,
    target: date,
    today: date,
    *,
    warn: bool = True,
) -> str:
    delta = (target - today).days
    if delta == 0:
        return _t(ru=f"{emoji} сегодня", uz=f"{emoji} bugun")
    date_str = format_day_month_short(target, today=today)
    suffix = format_relative_suffix(delta, warn=warn)
    return f"{emoji} {date_str} {suffix}"
