"""Date utilities for visa-bot domain."""

from datetime import date, datetime
from zoneinfo import ZoneInfo

from visa_bot.models.enums import Country

_COUNTRY_TZ: dict[Country, ZoneInfo] = {
    Country.UA: ZoneInfo("Europe/Kyiv"),
    Country.MD: ZoneInfo("Europe/Chisinau"),
    Country.UZ: ZoneInfo("Asia/Tashkent"),
}

_MONTHS_RU_SHORT: tuple[str, ...] = (
    "янв",
    "фев",
    "мар",
    "апр",
    "май",
    "июн",
    "июл",
    "авг",
    "сен",
    "окт",
    "ноя",
    "дек",
)


def parse_date(text: str) -> date:
    """Parse date from DD.MM.YYYY format.

    Raises ValueError on invalid input (validate-by-parsing pattern).
    """
    return datetime.strptime(text.strip(), "%d.%m.%Y").date()


def format_date_ru(d: date) -> str:
    """Format date as compact Russian: '25 мар'."""
    return f"{d.day} {_MONTHS_RU_SHORT[d.month - 1]}"


def today_for_country(country: Country) -> date:
    """Get today's date in the country's local timezone."""
    return datetime.now(tz=_COUNTRY_TZ[country]).date()


_MONTHS_RU_SHORT_CAPITALIZED: tuple[str, ...] = (
    "Янв",
    "Фев",
    "Мар",
    "Апр",
    "Май",
    "Июн",
    "Июл",
    "Авг",
    "Сен",
    "Окт",
    "Ноя",
    "Дек",
)


def format_date_full_ru(d: date) -> str:
    """Format date as full Russian: '29 Июл 1990'."""
    return f"{d.day} {_MONTHS_RU_SHORT_CAPITALIZED[d.month - 1]} {d.year}"
