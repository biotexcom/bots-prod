"""Universal main-card and sub-card header builders."""

from __future__ import annotations

import html as _html
from typing import Final

from libs.i18n import _city_display, _lang_var, _t
from potential.features.potential_pipeline.render.bmi import format_bmi
from potential.features.potential_pipeline.render.phone_format import (
    format_phones_block,
)
from potential.models.card_data import PotentialCardData

# Map stored blood-type enum string ("III+") → display ("III(+)") per design §7.6.
_BLOOD_DISPLAY: Final[dict[str, str]] = {
    "I+": "I(+)",
    "I-": "I(-)",
    "II+": "II(+)",
    "II-": "II(-)",
    "III+": "III(+)",
    "III-": "III(-)",
    "IV+": "IV(+)",
    "IV-": "IV(-)",
}


def _format_blood_type(value: str) -> str:
    """Translate stored enum to display form. UNKNOWN stays as the localized name."""
    if value in _BLOOD_DISPLAY:
        return _BLOOD_DISPLAY[value]
    # UNKNOWN ("Не знаю") path — let i18n handle the bilingual word.
    if _lang_var.get() == "uz":
        return "Bilmayman" if value == "Не знаю" else value
    return value


def _program_label(program_type: str) -> str:
    """Bilingual label for the program type. S15 introduces the actual values."""
    if program_type == "surrogate":
        return _t(ru="Сурмама", uz="Surma'ma")
    if program_type == "surrogate_donor":
        return _t(ru="Сурмама + донор", uz="Surma'ma + donor")
    return program_type  # Forward-compat: unknown labels render verbatim.


def _name_line(name_raw: str | None) -> str:
    raw = name_raw or _t(ru="без имени", uz="ismsiz")
    return f"<b>👩 {_html.escape(raw)}</b>"


def _age_city_line(age: int | None, city_value: str | None) -> str | None:
    parts: list[str] = []
    if age:
        suffix = _t(ru="лет", uz="yosh")
        parts.append(f"{age} {suffix}")
    if city_value:
        display = _city_display(city_value)
        parts.append(f"📍 {display}")
    return "  ".join(parts) if parts else None


def _blood_cesarean_children_line(
    blood_type: str | None,
    cesarean_count: int | None,
    children_count: int | None,
) -> str | None:
    parts: list[str] = []
    if blood_type:
        parts.append(f"🩸 {_format_blood_type(blood_type)}")
    if cesarean_count is not None and cesarean_count > 0:
        parts.append(f"✂️ {cesarean_count}")
    if children_count is not None and children_count > 0:
        parts.append(f"👶 {children_count}")
    return "  ".join(parts) if parts else None


def _program_line(program_type: str | None, *, bold_label: bool) -> str | None:
    if program_type is None:
        return None
    label = _program_label(program_type)
    label_block = f"<b>{label}</b>" if bold_label else label
    return f"🎯 {label_block}"


def _primary_username(card: PotentialCardData) -> str | None:
    """Lift the telegram_username from the primary phone (if any)."""
    primary = next((p for p in card.phones if p.is_primary), None)
    if primary and primary.telegram_username:
        return primary.telegram_username
    return None


def build_main_card_header(
    card: PotentialCardData,
    *,
    program_type: str | None = None,
) -> str:
    contact = card.contact
    lines: list[str] = [_name_line(contact.name)]
    age_city = _age_city_line(contact.age, contact.city)
    if age_city:
        lines.append(age_city)
    bmi_line = format_bmi(contact.height, contact.weight)
    if bmi_line:
        lines.append(bmi_line)
    bcc_line = _blood_cesarean_children_line(
        contact.blood_type,
        contact.cesarean_count,
        contact.children_count,
    )
    if bcc_line:
        lines.append(bcc_line)
    phones_block = format_phones_block(card.phones, _primary_username(card))
    if phones_block:
        lines.append("")
        lines.append(phones_block)
    prog = _program_line(program_type, bold_label=True)
    if prog:
        lines.append("")
        lines.append(prog)
    return "\n".join(lines)


def build_subcard_header(
    card: PotentialCardData,
    *,
    program_type: str | None = None,
) -> str:
    contact = card.contact
    lines: list[str] = [_name_line(contact.name)]
    age_city = _age_city_line(contact.age, contact.city)
    if age_city:
        lines.append(age_city)
    prog = _program_line(program_type, bold_label=True)
    if prog:
        lines.append("")
        lines.append(prog)
    return "\n".join(lines)
