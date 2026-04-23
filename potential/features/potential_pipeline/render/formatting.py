"""Pure presentation helpers -- no side effects, no DI."""

from __future__ import annotations

from call_bot.models.contact import Contact
from call_bot.models.contact_phone import ContactPhone
from libs.i18n import _blood_type_display, _city_display, _t
from potential.features.potential_pipeline.render.track_a_line import (
    build_track_a_line,
)
from potential.features.potential_pipeline.render.track_b_line import (
    build_track_b_line,
)
from potential.models.enums import CardMode, TrackStateKind
from potential.models.list_page import CandidateRow


def format_candidate_state_lines(row: CandidateRow) -> list[str]:
    """One or two state strings per candidate, per potential-list-ui.md.

    S5 extends: returns Track A + Track B lines when both active; falls back
    to the single active track's line; shows placeholders for empty/final.
    """
    # Final state short-circuits.
    if row.card_mode == CardMode.REJECTED:
        return [_t(ru="🔴 Не подходит по анализам", uz="🔴 Tahlillar mos emas")]
    if row.card_mode == CardMode.NOT_JOINED:
        return [_t(ru="🏁❌ Не попала в программу", uz="🏁❌ Dasturga tushmagan")]
    # No events (all empty) -> brand new.
    all_empty = (
        row.track_a.kind == TrackStateKind.EMPTY
        and row.track_b.kind == TrackStateKind.EMPTY
        and row.track_c.kind == TrackStateKind.EMPTY
    )
    if all_empty:
        return [_t(ru="🆕 Новая карточка", uz="🆕 Yangi karta")]
    lines: list[str] = []
    if row.track_a.kind != TrackStateKind.EMPTY:
        lines.append(build_track_a_line(row.track_a))
    if row.track_b.kind != TrackStateKind.EMPTY:
        lines.append(build_track_b_line(row.track_b))
    # S6 extends with track_c when active.
    if lines:
        return lines
    return [_t(ru="💤 Без задач", uz="💤 Vazifalar yo'q")]


def _bmi_icon(bmi: float) -> str:
    if bmi < 16 or bmi > 35:
        return "🔴"
    if bmi < 18.5 or bmi >= 25:
        return "⚠️"
    return "✅"


def _format_phone_row(p: ContactPhone, index: int) -> list[str]:
    marks: list[str] = []
    if p.is_primary:
        marks.append("⭐")
    if p.has_telegram:
        marks.append("📱")
    if p.has_whatsapp:
        marks.append("💬")
    suffix = f" {''.join(marks)}" if marks else ""
    lines = [f"  {index}. {p.phone}{suffix}"]
    if p.has_telegram and p.telegram_username:
        lines.append(f"     TG: @{p.telegram_username}")
    return lines


def format_card_header(contact: Contact, phones: list[ContactPhone]) -> str:
    """Multi-line top block per main-card.md. Hides empty fields."""
    lines: list[str] = []

    # Name + age
    name = contact.name or _t(ru="без имени", uz="ismsiz")
    if contact.age:
        lines.append(f"👩 {name}, {contact.age} лет")
    else:
        lines.append(f"👩 {name}")

    # City / height / weight / BMI
    parts: list[str] = []
    if contact.city:
        city_display = _city_display(contact.city)
        parts.append(f"🏙 {city_display}")
    if contact.height and contact.weight:
        bmi_val = contact.weight / ((contact.height / 100) ** 2)
        icon = _bmi_icon(bmi_val)
        parts.append(f"{contact.height}/{contact.weight} | BMI {bmi_val:.1f} {icon}")
    if parts:
        lines.append(" | ".join(parts))

    # Phones block
    if phones:
        lines.append("")
        lines.append(_t(ru="📞 Телефоны:", uz="📞 Telefonlar:"))
        for i, p in enumerate(phones, start=1):
            lines.extend(_format_phone_row(p, i))

    # Blood type + children
    tail: list[str] = []
    if contact.blood_type:
        tail.append(f"🏥 {_blood_type_display(contact.blood_type)}")
    if contact.children_count and contact.children_count > 0:
        children_part = _t(
            ru=f"Дети: {contact.children_count}",
            uz=f"Bolalar: {contact.children_count}",
        )
        if contact.cesarean_count and contact.cesarean_count > 0:
            cs_part = _t(
                ru=f" (КС: {contact.cesarean_count})",
                uz=f" (KS: {contact.cesarean_count})",
            )
            children_part += cs_part
        tail.append(children_part)
    if tail:
        lines.append("")
        lines.append(" | ".join(tail))

    return "\n".join(lines)
