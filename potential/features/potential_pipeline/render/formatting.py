"""Pure presentation helpers -- no side effects, no DI."""

from __future__ import annotations

from datetime import date

from call_bot.models.contact import Contact
from call_bot.models.contact_phone import ContactPhone
from libs.common.time import business_today
from libs.i18n import _blood_type_display, _city_display, _t
from potential.features.potential_pipeline.render.final_line import build_final_line
from potential.features.potential_pipeline.render.idle_line import build_idle_line
from potential.features.potential_pipeline.render.track_a_line import (
    build_track_a_line,
)
from potential.features.potential_pipeline.render.track_a_list_line import (
    build_track_a_list_line,
)
from potential.features.potential_pipeline.render.track_b_line import (
    build_track_b_line,
)
from potential.features.potential_pipeline.render.track_b_list_line import (
    build_track_b_list_line,
)
from potential.features.potential_pipeline.render.track_c_list_line import (
    build_track_c_list_line,
)
from potential.features.potential_pipeline.render.track_d_list_line import (
    build_track_d_list_line,
)
from potential.models.enums import PriorityGroup, TrackStateKind
from potential.models.list_page import CandidateRow


def format_candidate_state_lines(
    row: CandidateRow, today: date | None = None
) -> list[str]:
    """Phase S11: dispatch by priority_group, use relative-date list lines.

    Returns one or two state strings per candidate (spec §1.4 + §1.5).
    Multi-track rows render with `↳` continuation marker handled by
    `ListTemplates.row` — this function returns the raw state strings only.
    """
    if today is None:
        today = business_today()

    group = row.priority_group

    if group in (PriorityGroup.REJECTED, PriorityGroup.NOT_JOINED):
        return [build_final_line(row, today)]

    if group == PriorityGroup.NEW:
        return [_t(ru="🆕 Новая карточка", uz="🆕 Yangi karta")]

    if group == PriorityGroup.IDLE:
        return [build_idle_line(row, today)]

    lines: list[str] = []
    if row.track_a.kind != TrackStateKind.EMPTY:
        line = build_track_a_list_line(row.track_a, today)
        if not line:
            line = build_track_a_line(row.track_a)
        lines.append(line)
    if row.track_b.kind != TrackStateKind.EMPTY:
        line = build_track_b_list_line(row.track_b, today)
        if not line:
            line = build_track_b_line(row.track_b)
        lines.append(line)
    if row.track_c.kind != TrackStateKind.EMPTY:
        line = build_track_c_list_line(row.track_c, today)
        if line:
            lines.append(line)
    track_d_line = build_track_d_list_line(row.track_d, today)
    if track_d_line:
        lines.append(track_d_line)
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
    """Phase S12: HTML-escape `telegram_username` (trainee-supplied) — main
    card uses `parse_mode="HTML"`. `phone` is digits-only by Pydantic validator
    so it's safe; we still escape to be defensive (zero cost on digit strings).
    """
    import html as _html

    marks: list[str] = []
    if p.is_primary:
        marks.append("⭐")
    if p.has_telegram:
        marks.append("📱")
    if p.has_whatsapp:
        marks.append("💬")
    suffix = f" {''.join(marks)}" if marks else ""
    lines = [f"  {index}. {_html.escape(p.phone)}{suffix}"]
    if p.has_telegram and p.telegram_username:
        lines.append(f"     TG: @{_html.escape(p.telegram_username)}")
    return lines


def format_card_header(contact: Contact, phones: list[ContactPhone]) -> str:
    """Multi-line top block per main-card.md. Hides empty fields.

    Phase S12 — main card uses `parse_mode="HTML"`. Trainee-supplied strings
    (`contact.name`, phone usernames) are HTML-escaped at this boundary so
    `<`/`>`/`&` in user data never break the parse (review-pr finding C1).
    """
    import html as _html

    lines: list[str] = []

    # Name + age (escape user-supplied name).
    raw_name = contact.name or _t(ru="без имени", uz="ismsiz")
    name = _html.escape(raw_name)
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
