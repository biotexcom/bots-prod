"""Bilingual i18n helpers with per-request language via ContextVar."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from contextvars import ContextVar
from typing import Literal

type Lang = Literal["ru", "uz"]

_lang_var: ContextVar[str] = ContextVar("lang", default="ru")

_SUPPORTED_LANGS: frozenset[Lang] = frozenset({"uz"})
_DEFAULT_LANG: Lang = "ru"


def detect_lang(code: str | None) -> Lang:
    """Resolve a Telegram ``language_code`` to a supported UI language.

    The single rule used at every transport boundary (Telegram middleware,
    webapp auth dependency): a code starting with a supported tag -> that
    language; everything else -> the default (``ru``).
    """
    prefix = code or ""
    for lang in _SUPPORTED_LANGS:
        if prefix.startswith(lang):
            return lang
    return _DEFAULT_LANG


def current_lang() -> Lang:
    """The current UI language, narrowed to the supported set ``{ru, uz}``.

    Reads ``_lang_var`` (a plain ``ContextVar[str]``) and collapses any
    unexpected value to the default. Use this instead of hand-rolling
    ``"uz" if _lang_var.get() == "uz" else "ru"`` when a caller needs the
    narrowed ``Lang`` type (e.g. to pass to a ``Literal``-typed parameter).
    """
    return "uz" if _lang_var.get() == "uz" else "ru"


def _t(ru: str, uz: str | None = None) -> str:
    """Pick language by current ContextVar value. If uz not provided, returns ru."""
    if uz is None:
        return ru
    return ru if _lang_var.get() == "ru" else uz


def _plural_ru(n: int, one: str, few: str, many: str) -> str:
    """Russian pluralization: 1 kontakt, 2 kontakta, 5 kontaktov."""
    if n % 10 == 1 and n % 100 != 11:
        return one
    if 2 <= n % 10 <= 4 and (n % 100 < 10 or n % 100 >= 20):
        return few
    return many


def _plural_uz(n: int, one: str, other: str) -> str:
    """Uzbek pluralization: 1 kontakt, 2 kontaktlar."""
    return one if n == 1 else other


_CITY_UZ: dict[str, str] = {
    "Ташкент": "Toshkent",
    "Андижанская": "Andijon",
    "Бухарская": "Buxoro",
    "Джизакская": "Jizzax",
    "Кашкадарьинская": "Qashqadaryo",
    "Навоийская": "Navoiy",
    "Наманганская": "Namangan",
    "Самаркандская": "Samarqand",
    "Сурхандарьинская": "Surxondaryo",
    "Сырдарьинская": "Sirdaryo",
    "Ташкентская": "Toshkent v.",
    "Ферганская": "Farg'ona",
    "Хорезмская": "Xorazm",
    "Каракалпакстан": "Qoraqalpog'iston",
}

_BLOOD_TYPE_UZ: dict[str, str] = {
    "Не знаю": "Bilmayman",
}


def _city_display(city: str | None) -> str | None:
    """Translate city to display language. Russian stored, Uzbek on demand."""
    if city is None:
        return None
    if _lang_var.get() == "uz":
        return _CITY_UZ.get(city, city)
    return city


def _blood_type_display(blood_type: str | None) -> str | None:
    """Translate blood type to display language."""
    if blood_type is None:
        return None
    if _lang_var.get() == "uz":
        return _BLOOD_TYPE_UZ.get(blood_type, blood_type)
    return blood_type


@asynccontextmanager
async def lang_preserved() -> AsyncIterator[None]:
    """Restore the ambient UI language after a cross-surface call.

    A board render (the lab's per-room `force_lang` / the doctor's `force_ru`)
    sets `_lang_var`
    for its own group and never sets it back — correct INSIDE that surface,
    a leak when the call came from another one (live 2026-08-01: a manager's
    reschedule press repainted his own card in Uzbek). Wrap the crossing, not
    the surface."""
    saved = _lang_var.get()
    try:
        yield
    finally:
        _lang_var.set(saved)
