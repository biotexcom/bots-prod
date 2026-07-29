"""Universal main-card and sub-card header builders."""

from __future__ import annotations

import html as _html

from apps.potential.models.card_data import PotentialCardData
from libs.core.i18n import _city_display, _plural_ru, _t
from libs.models.age import display_age
from libs.templates.anketa_block import format_anketa_block


def _program_label(program_type: str) -> str:
    """Bilingual label for the program type. S15 introduces the actual values."""
    if program_type == "surrogate":
        return _t(ru="Сурмама", uz="Surma'ma")
    if program_type == "surrogate_donor":
        return _t(ru="Сурмама + донор", uz="Surma'ma + donor")
    if program_type == "donor":
        return _t(ru="Донор", uz="Donor")
    return program_type  # Forward-compat: unknown labels render verbatim.


def _name_line(name_raw: str | None) -> str:
    raw = name_raw or _t(ru="без имени", uz="ismsiz")
    return f"<b>👩 {_html.escape(raw)}</b>"


def _age_city_line(age: int | None, city_value: str | None) -> str | None:
    parts: list[str] = []
    if age:
        # fix-2 ledger 12: «33 лет» → «33 года». UZ «yosh» is invariant.
        suffix = _t(ru=_plural_ru(age, "год", "года", "лет"), uz="yosh")
        parts.append(f"{age} {suffix}")
    if city_value:
        display = _city_display(city_value)
        parts.append(f"📍 {display}")
    return "  ".join(parts) if parts else None


def _program_line(program_type: str | None, *, bold_label: bool) -> str | None:
    if program_type is None:
        return None
    label = _program_label(program_type)
    label_block = f"<b>{label}</b>" if bold_label else label
    return f"🎯 {label_block}"


def build_main_card_header(
    card: PotentialCardData,
    *,
    program_type: str | None = None,
) -> str:
    contact = card.contact
    block = format_anketa_block(
        title=_t(ru="📋 Анкета", uz="📋 Anketa"),
        name=contact.name,
        city=contact.city,
        age=display_age(contact),
        height=contact.height,
        weight=contact.weight,
        children_count=contact.children_count,
        cesarean_count=contact.cesarean_count,
        blood_type=contact.blood_type,
        phones=card.phones,
    )
    prog = _program_line(program_type, bold_label=True)
    if prog:
        return f"{block}\n\n{prog}"
    return block


def build_subcard_header(
    card: PotentialCardData,
    *,
    program_type: str | None = None,
) -> str:
    contact = card.contact
    lines: list[str] = [_name_line(contact.name)]
    age_city = _age_city_line(display_age(contact), contact.city)
    if age_city:
        lines.append(age_city)
    prog = _program_line(program_type, bold_label=True)
    if prog:
        lines.append("")
        lines.append(prog)
    return "\n".join(lines)
