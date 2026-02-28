"""Bilingual i18n helpers for call-bot."""

from call_bot.config import get_settings


def _t(ru: str, uz: str) -> str:
    """Pick language by BOT_LANG setting."""
    return ru if get_settings().bot_lang == "ru" else uz


def _plural_ru(n: int, one: str, few: str, many: str) -> str:
    """Russian pluralization: 1 контакт, 2 контакта, 5 контактов."""
    if n % 10 == 1 and n % 100 != 11:
        return one
    if 2 <= n % 10 <= 4 and (n % 100 < 10 or n % 100 >= 20):
        return few
    return many


def _plural_uz(n: int, one: str, other: str) -> str:
    """Uzbek pluralization: 1 kontakt, 2 kontaktlar."""
    return one if n == 1 else other
