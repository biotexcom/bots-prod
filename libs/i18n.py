"""Bilingual i18n helpers with per-request language via ContextVar."""

from contextvars import ContextVar

_lang_var: ContextVar[str] = ContextVar("lang", default="ru")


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
