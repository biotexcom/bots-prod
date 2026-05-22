"""Pure presentation helpers -- no side effects, no DI."""

from __future__ import annotations

from datetime import date

from call_bot.models.contact import Contact
from call_bot.models.contact_phone import ContactPhone
from libs.common.time import business_today
from libs.i18n import _blood_type_display, _city_display, _lang_var, _t
from potential.features.potential_pipeline.render.idle_line import build_idle_line
from potential.features.potential_pipeline.render.track_a_list_line import (
    build_track_a_list_line,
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
from potential.models.enums import FilterCategory, PriorityGroup, TrackStateKind
from potential.models.list_page import CandidateRow
from potential.services.track_state.priority import (
    group_for_track,
    list_visible_tracks,
)

_FILTER_TO_TRACK: dict[FilterCategory, str] = {
    FilterCategory.TRACK_A: "A",
    FilterCategory.TRACK_B: "B",
    FilterCategory.TRACK_C: "C",
    FilterCategory.TRACK_D: "D",
}


def _wrap_short(ru: str, uz: str) -> str:
    import html as _html

    raw = uz if _lang_var.get() == "uz" else ru
    return f"<b>«{_html.escape(raw)}»</b>" if raw else ""


def _get_short_text(row: CandidateRow, letter: str) -> str:
    if letter == "B":
        state = row.track_b
        if state.kind == TrackStateKind.TREATMENT_ACTIVE:
            return _wrap_short(state.short_ru, state.short_uz)
        if state.kind == TrackStateKind.WAITING_DONOR_VERDICT:
            return _wrap_short(state.donor_short_ru, state.donor_short_uz)
        return ""
    if letter == "C":
        state_c = row.track_c
        return _wrap_short(state_c.description_ru, state_c.description_uz)
    if letter == "D":
        state_d = row.track_d
        if state_d.flight_phase == "rescheduled":
            return _wrap_short(state_d.flight_short_ru, state_d.flight_short_uz)
        if state_d.dif_phase == "rescheduled":
            return _wrap_short(state_d.dif_short_ru, state_d.dif_short_uz)
    return ""


def format_candidate_state_lines(
    row: CandidateRow,
    today: date | None = None,
    *,
    filter_: FilterCategory | None = None,
) -> list[str]:
    if today is None:
        today = business_today()

    group = row.priority_group

    if group == PriorityGroup.NEW:
        return ["🆕"]

    if group == PriorityGroup.IDLE:
        line, short = build_idle_line(row, today)
        result = [line]
        if short:
            result.append(short)
        return result

    visible = list_visible_tracks(row)
    if not visible:
        line, short = build_idle_line(row, today)
        result = [line]
        if short:
            result.append(short)
        return result

    matched = _FILTER_TO_TRACK.get(filter_) if filter_ is not None else None
    if matched and matched in visible:
        rest = sorted(
            [v for v in visible if v != matched],
            key=lambda letter: int(group_for_track(row, letter)),
        )
        sorted_visible = [matched, *rest]
    else:
        sorted_visible = sorted(
            visible, key=lambda letter: int(group_for_track(row, letter))
        )

    from potential.features.potential_pipeline.render.track_line import TrackLine

    builders = {
        "A": lambda: build_track_a_list_line(row.period, row.coke, today),
        "B": lambda: build_track_b_list_line(row.track_b, today),
        "C": lambda: build_track_c_list_line(row.track_c, today),
        "D": lambda: build_track_d_list_line(row.track_d, today),
    }

    lines: list[str] = []
    for letter in sorted_visible:
        result = builders[letter]()
        if result is None:
            continue
        line = result.text if isinstance(result, TrackLine) else result
        if line:
            lines.append(line)
            short = _get_short_text(row, letter)
            if short:
                lines.append(short)
    return lines if lines else ["🆕"]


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

    from libs.telegram.custom_emoji import (
        TELEGRAM_EMOJI_ID,
        WHATSAPP_EMOJI_ID,
        custom_emoji_tag,
    )

    marks: list[str] = []
    if p.is_primary:
        marks.append("⭐")
    if p.has_telegram:
        marks.append(custom_emoji_tag(TELEGRAM_EMOJI_ID, "📱"))
    if p.has_whatsapp:
        marks.append(custom_emoji_tag(WHATSAPP_EMOJI_ID, "💬"))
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
