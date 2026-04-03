"""Call report row builder — 15-column row from primitives.

No imports from call_bot/ — all text rendering done in handler.
"""

from __future__ import annotations

from libs.common.timezone import now_kyiv
from libs.i18n import _t


def results_sheet_title() -> str:
    """Bilingual results sheet name."""
    return _t(ru="Результаты", uz="Natijalar")


def potential_sheet_title() -> str:
    """Bilingual potential sheet name."""
    return _t(ru="Потенциальные", uz="Potentsial")


def spreadsheet_title(pseudonym: str) -> str:
    """Spreadsheet title for a trainee."""
    return _t(ru=f"Звонки — {pseudonym}", uz=f"Qo'ng'iroqlar — {pseudonym}")


def headers() -> list[str]:
    """15 column headers in current language (RU/UZ)."""
    return [
        _t(ru="Дата", uz="Sana"),
        _t(ru="Время", uz="Vaqt"),
        _t(ru="Телефон", uz="Telefon"),
        _t(ru="Имя", uz="Ism"),
        _t(ru="Город", uz="Shahar"),
        _t(ru="Возраст", uz="Yosh"),
        _t(ru="Рост", uz="Bo'y"),
        _t(ru="Вес", uz="Vazn"),
        _t(ru="Дети", uz="Bolalar"),
        _t(ru="Кесарево", uz="Kesarevo"),
        _t(ru="Группа крови", uz="Qon guruhi"),
        _t(ru="Решение", uz="Qaror"),
        _t(ru="Длительность (сек)", uz="Davomiylik (sek)"),
        _t(ru="Unitalk код", uz="Unitalk kod"),
        _t(ru="Unitalk текст", uz="Unitalk matn"),
    ]


def build_row(
    *,
    phone: str,
    name: str | None,
    city: str | None,
    age: int | None,
    height: int | None,
    weight: int | None,
    children_count: int | None,
    cesarean_count: str | None,
    blood_type: str | None,
    disposition_text: str,
    seconds_talk: int,
    unitalk_code: str,
    unitalk_text: str,
) -> list[str]:
    """Build 15-column row from primitives. No call_bot imports."""
    now = now_kyiv()
    return [
        now.strftime("%d.%m.%Y"),
        now.strftime("%H:%M"),
        phone,
        name or "",
        city or "",
        str(age) if age is not None else "",
        str(height) if height is not None else "",
        str(weight) if weight is not None else "",
        str(children_count) if children_count is not None else "",
        cesarean_count or "",
        blood_type or "",
        disposition_text,
        str(seconds_talk),
        unitalk_code,
        unitalk_text,
    ]


def potential_headers() -> list[str]:
    """12 column headers for the 'Потенциальные' sheet."""
    return [
        _t(ru="Дата", uz="Sana"),
        _t(ru="Время", uz="Vaqt"),
        _t(ru="Телефон", uz="Telefon"),
        _t(ru="Имя", uz="Ism"),
        _t(ru="Город", uz="Shahar"),
        _t(ru="Возраст", uz="Yosh"),
        _t(ru="Рост", uz="Bo'y"),
        _t(ru="Вес", uz="Vazn"),
        _t(ru="Дети", uz="Bolalar"),
        _t(ru="Кесарево", uz="Kesarevo"),
        _t(ru="Группа крови", uz="Qon guruhi"),
        _t(ru="Решение", uz="Qaror"),
    ]


def build_potential_row(
    *,
    phone: str,
    name: str | None,
    city: str | None,
    age: int | None,
    height: int | None,
    weight: int | None,
    children_count: int | None,
    cesarean_count: str | None,
    blood_type: str | None,
    disposition_text: str,
) -> list[str]:
    """Build 12-column row for 'Потенциальные' sheet. No call_bot imports."""
    now = now_kyiv()
    return [
        now.strftime("%d.%m.%Y"),
        now.strftime("%H:%M"),
        phone,
        name or "",
        city or "",
        str(age) if age is not None else "",
        str(height) if height is not None else "",
        str(weight) if weight is not None else "",
        str(children_count) if children_count is not None else "",
        cesarean_count or "",
        blood_type or "",
        disposition_text,
    ]
