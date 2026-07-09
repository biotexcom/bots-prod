"""Shared contact-anketa block for Обзвон + Потенциальные main cards (Bug 9).

Label-per-line (обзвон style), phone block on top, standalone BMI line.
A field's line is rendered only when its value `is not None` (0 IS shown).

Both cards render with `parse_mode=HTML` (global `DefaultBotProperties` in
`libs/providers/infra.py`), so the free-text `name` is HTML-escaped here — the
single embedding boundary for this block. Enum-derived fields (city, blood
type) go through `_city_display`/`_blood_type_display` and carry no HTML-special
characters, so they need no escaping.
"""

from __future__ import annotations

import html as _html
from typing import Final

from libs.core.i18n import _blood_type_display, _city_display, _t
from libs.models.contact_phone import ContactPhone
from libs.templates.phone_block import format_phone_block

_NORMAL_MIN: Final[float] = 18
_NORMAL_MAX: Final[float] = 33


def format_bmi_line(height_cm: int | None, weight_kg: int | None) -> str:
    """Standalone `📊 ИМТ: X` line. Suffix ⬆️/⬇️ only when out of [18, 33].

    No «!». Empty string when height or weight is missing/zero.
    """
    if not height_cm or not weight_kg:
        return ""
    height_m = height_cm / 100
    bmi = weight_kg / (height_m * height_m)
    kg = _t(ru="кг", uz="kg")
    if bmi < _NORMAL_MIN:
        delta = round(_NORMAL_MIN * height_m * height_m - weight_kg)
        return f"📊 ИМТ: {bmi:.1f} ⬆️ +{delta} {kg}"
    if bmi > _NORMAL_MAX:
        delta = round(weight_kg - _NORMAL_MAX * height_m * height_m)
        return f"📊 ИМТ: {bmi:.1f} ⬇️ −{delta} {kg}"
    return f"📊 ИМТ: {bmi:.1f}"


def format_anketa_block(  # noqa: C901, PLR0913
    *,
    title: str,
    name: str | None,
    city: str | None,
    age: int | None,
    height: int | None,
    weight: int | None,
    children_count: int | None,
    cesarean_count: int | None,
    blood_type: str | None,
    phones: list[ContactPhone] | None,
) -> str:
    """Title + phone block + label-per-line anketa. Used by BOTH cards."""
    lines: list[str] = [title]
    block = format_phone_block(phones or [])
    if block:
        lines.append(block)
    if name is not None:
        lines.append(f"👤 {_html.escape(name)}")
    if city is not None:
        lines.append(f"🏙 {_city_display(city)}")
    if age is not None:
        lines.append(f"🎂 {_t(ru='Возраст', uz='Yosh')}: {age}")
    if height is not None:
        lines.append(f"📏 {_t(ru='Рост', uz="Bo'y")}: {height} {_t(ru='см', uz='sm')}")
    if weight is not None:
        lines.append(f"⚖️ {_t(ru='Вес', uz='Vazn')}: {weight} {_t(ru='кг', uz='kg')}")
    bmi = format_bmi_line(height, weight)
    if bmi:
        lines.append(bmi)
    if children_count is not None:
        lines.append(f"👶 {_t(ru='Детей', uz='Bolalar')}: {children_count}")
    if cesarean_count is not None:
        lines.append(f"🏥 {_t(ru='Кесарево', uz='Kesarevo')}: {cesarean_count}")
    if blood_type is not None:
        lines.append(
            f"🩸 {_t(ru='Группа крови', uz='Qon guruhi')}: "
            f"{_blood_type_display(blood_type)}"
        )
    return "\n".join(lines)
