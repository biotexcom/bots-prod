"""Phase S11 — bilingual weekday short names + header date phrase.

Avoids `locale.setlocale` (process-wide global state) — uses two static maps.
"""

from __future__ import annotations

from datetime import date
from typing import Final

from libs.core.date_format import (  # re-export (back-compat for potential)
    _MONTH_RU,
    _MONTH_UZ,
    format_day_month,
    format_day_month_short,
)
from libs.core.i18n import _lang_var, _t

__all__ = [
    "format_date_with_relative",
    "format_day_month",
    "format_day_month_short",
    "format_relative_suffix",
    "header_date_phrase",
    "weekday_short",
]

_DOW_RU: Final[tuple[str, ...]] = ("Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс")
_DOW_UZ: Final[tuple[str, ...]] = ("Dush", "Sesh", "Chor", "Pay", "Juma", "Shan", "Yak")


def weekday_short(d: date) -> str:
    idx = d.weekday()
    return _DOW_UZ[idx] if _lang_var.get() == "uz" else _DOW_RU[idx]


def header_date_phrase(today: date) -> str:
    dow = weekday_short(today)
    return _t(
        ru=f"🗓 {dow}, {today.day} {_MONTH_RU[today.month]}",
        uz=f"🗓 {dow}, {today.day} {_MONTH_UZ[today.month]}",
    )


def format_relative_suffix(days_delta: int, *, warn: bool = True) -> str:
    if days_delta == 0:
        return ""
    if days_delta > 0:
        return _t(ru=f"через {days_delta} дн.", uz=f"{days_delta} k. keyin")
    n = -days_delta
    if warn:
        return _t(ru=f"⚠️ {n} дн. назад", uz=f"⚠️ {n} k. oldin")
    return _t(ru=f"{n} дн. назад", uz=f"{n} k. oldin")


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
