"""Phase S11 — bilingual relative-date phrases for the trainee list view."""

from __future__ import annotations

from libs.core.i18n import _lang_var, _plural_ru, _plural_uz, _t


def days_word(n: int) -> str:
    if _lang_var.get() == "uz":
        return _plural_uz(n, "kun", "kun")
    return _plural_ru(n, "день", "дня", "дней")


def relative_date_phrase(days_offset: int) -> str:
    if days_offset == 0:
        return _t(ru="сегодня", uz="bugun")
    if days_offset == 1:
        return _t(ru="завтра", uz="ertaga")
    if days_offset == -1:
        return _t(ru="1 день назад", uz="1 kun oldin")
    if days_offset > 1:
        n = days_offset
        return _t(ru=f"через {n} {days_word(n)}", uz=f"{n} kundan keyin")
    n = -days_offset
    return _t(ru=f"{n} {days_word(n)} назад", uz=f"{n} kun oldin")
