"""Pure presentation helpers -- no side effects, no DI."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import date

from apps.potential.common.constants import COKE_COURSE_DAYS
from apps.potential.features.potential_pipeline.render.action_icon import ActionIcon
from apps.potential.features.potential_pipeline.render.idle_line import build_idle_line
from apps.potential.features.potential_pipeline.render.track_a_list_line import (
    build_track_a_list_line,
)
from apps.potential.features.potential_pipeline.render.track_b_stage_view import (
    build_b_winner_line,
)
from apps.potential.features.potential_pipeline.render.track_b_treatment_line import (
    build_treatment_lines,
)
from apps.potential.features.potential_pipeline.render.track_c_list_line import (
    build_track_c_list_line,
)
from apps.potential.features.potential_pipeline.render.track_d_list_line import (
    build_track_d_list_line,
)
from apps.potential.features.potential_pipeline.render.track_line import TrackLine
from apps.potential.features.potential_pipeline.render.verdict_plan_hint import (
    plan_hint_texts,
)
from apps.potential.models.enums import (
    FilterCategory,
    PriorityGroup,
    TrackBStageKind,
    TrackStateKind,
)
from apps.potential.models.list_page import CandidateRow
from apps.potential.models.period_enums import CokeKind, PeriodKind
from apps.potential.services.track_state.priority import (
    group_for_track,
    list_visible_tracks,
)
from libs.core.i18n import _blood_type_display, _city_display, _plural_ru, _t
from libs.core.timezone import business_today
from libs.models.age import display_age
from libs.models.contact import Contact
from libs.models.contact_phone import ContactPhone


@dataclass(frozen=True, slots=True)
class ListExpandable:
    icon: str
    full_ru: str
    full_uz: str


@dataclass(frozen=True, slots=True)
class CandidateListView:
    main_line: str
    is_overdue: bool
    expandables: list[ListExpandable]


_FILTER_TO_TRACK: dict[FilterCategory, str] = {
    FilterCategory.TRACK_A: "A",
    FilterCategory.TRACK_B: "B",
    FilterCategory.TRACK_C: "C",
    FilterCategory.TRACK_D: "D",
}


def _count_overdue_tracks(row: CandidateRow, today: date) -> int:
    count = 0
    if (
        row.period.kind == PeriodKind.WAITING
        and row.period.expected
        and row.period.expected < today
    ):
        count += 1
    coke_limit = COKE_COURSE_DAYS * (1 + row.coke.extension_count)
    if row.coke.kind == CokeKind.ACTIVE and row.coke.coke_day > coke_limit:
        count += 1
    a = row.analyses
    if (
        a.kind == TrackBStageKind.ACTIVE
        and a.appointment_date is not None
        and a.appointment_date < today
    ):
        count += 1
    d1 = row.doctor_1st
    if (
        d1.kind == TrackBStageKind.ACTIVE
        and d1.scheduled_date is not None
        and d1.scheduled_date < today
    ):
        count += 1
    d2 = row.doctor_2nd
    if (
        d2.kind == TrackBStageKind.ACTIVE
        and d2.scheduled_date is not None
        and d2.scheduled_date < today
    ):
        count += 1
    if row.track_c.kind == TrackStateKind.OTHER_ACTIVE and row.track_c.overdue_days > 0:
        count += 1
    td = row.track_d
    if td.flight_phase == "rescheduled" and td.flight_date and td.flight_date < today:
        count += 1
    if (
        td.dif_phase == "rescheduled"
        and td.dif_date is not None
        and td.dif_date < today
    ):
        count += 1
    return count


def plan_hint_for_row(row: CandidateRow) -> tuple[str, str]:
    """ф6 §4.3-E: the row's remaining-plan hint as (full_ru, full_uz) Markdown,
    ('', '') when nothing remains. When a partial re-take is ACTIVE, the hint
    LEADS with the bold «Сдаёт: {labels}.» line (omitted when its text is empty,
    Clarify 1). Both doctors' steps merge into ONE icon per type — fix-4 F2-08
    retired the per-doctor attribution this used to switch on."""
    hint_ru, hint_uz = plan_hint_texts(row.verdict_plan.remaining())
    a = row.analyses
    if a.kind is TrackBStageKind.ACTIVE and a.is_retake and a.full_ru:
        bold_ru = f"**Сдаёт: {a.full_ru}.**"
        bold_uz = f"**Topshiradi: {a.full_uz or a.full_ru}.**"
        hint_ru = f"{bold_ru}\n{hint_ru}" if hint_ru else bold_ru
        hint_uz = f"{bold_uz}\n{hint_uz}" if hint_uz else bold_uz
    return hint_ru, hint_uz


def format_candidate_view(  # noqa: C901, PLR0912
    row: CandidateRow,
    today: date | None = None,
    *,
    filter_: FilterCategory | None = None,
) -> CandidateListView | None:
    if today is None:
        today = business_today()

    visible = list_visible_tracks(row)
    if not visible:
        return None

    builders: dict[str, Callable[[], TrackLine | None]] = {
        "A": lambda: build_track_a_list_line(row.period, row.coke, today),
        "B": lambda: build_b_winner_line(row, today),
        "C": lambda: build_track_c_list_line(row.track_c, today),
        "D": lambda: build_track_d_list_line(row.track_d, today),
    }

    track_lines: list[tuple[str, TrackLine]] = []
    for letter in visible:
        tl = builders[letter]()
        if tl is not None:
            track_lines.append((letter, tl))

    if not track_lines:
        return None

    track_lines.sort(key=lambda pair: int(group_for_track(row, pair[0])))

    # Treatment yields to every other active stage (design §4.2 п.4): it is the
    # row's main `↳` line ONLY when it is the lone active stage. Two demotion
    # cases, both producing a treatment accordion instead of the main line:
    treatment_tl: TrackLine | None = None
    if row.treatment.kind == TrackBStageKind.ACTIVE:
        if group_for_track(row, "B") != PriorityGroup.TREATMENT:
            # (a) a non-treatment B stage won the row → treatment → accordion.
            # F2-24: the deleted list twin is replaced by the CARD builder, so
            # the demoted accordion reads the same rule as everything else.
            demoted = build_treatment_lines(row.treatment, today)
            treatment_tl = demoted[0] if demoted else None
        elif len(track_lines) > 1:
            # (b) treatment is the sole B stage but other tracks (A/C/D) are
            # active → demote it from the main line to the accordion.
            b_idx = next(
                (i for i, (letter, _) in enumerate(track_lines) if letter == "B"),
                None,
            )
            if b_idx is not None:
                treatment_tl = track_lines.pop(b_idx)[1]

    matched = _FILTER_TO_TRACK.get(filter_) if filter_ is not None else None
    if matched:
        for i, (letter, _) in enumerate(track_lines):
            if letter == matched:
                track_lines.insert(0, track_lines.pop(i))
                break

    _, main_tl = track_lines[0]
    expandables: list[ListExpandable] = []

    if main_tl.full_ru or main_tl.full_uz:
        expandables.append(
            ListExpandable(icon="", full_ru=main_tl.full_ru, full_uz=main_tl.full_uz)
        )

    # ф6 §4.3-E: the live remaining-plan hint under EVERY main line (started
    # steps already left `remaining()`, so a live line is never duplicated).
    hint_ru, hint_uz = plan_hint_for_row(row)
    if hint_ru or hint_uz:
        expandables.append(ListExpandable(icon="", full_ru=hint_ru, full_uz=hint_uz))

    if treatment_tl and (treatment_tl.full_ru or treatment_tl.full_uz):
        expandables.append(
            ListExpandable(
                icon=ActionIcon.TREATMENT.value,
                full_ru=treatment_tl.full_ru,
                full_uz=treatment_tl.full_uz,
            )
        )

    total_overdue = _count_overdue_tracks(row, today)
    main_shows_overdue = "⚠️" in main_tl.text
    hidden_overdue = total_overdue - (1 if main_shows_overdue else 0)

    return CandidateListView(
        main_line=main_tl.text,
        is_overdue=hidden_overdue > 0,
        expandables=expandables,
    )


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

    view = format_candidate_view(row, today, filter_=filter_)
    if view is None:
        line, short = build_idle_line(row, today)
        result = [line]
        if short:
            result.append(short)
        return result

    return [view.main_line]


def _bmi_icon(bmi: float) -> str:
    if bmi < 16 or bmi > 35:
        return "🔴"
    if bmi < 18.5 or bmi >= 25:
        return "⚠️"
    return "✅"


def _format_phone_row(p: ContactPhone, index: int, *, show_star: bool) -> list[str]:
    """Phase S12: HTML-escape `telegram_username` (trainee-supplied) — main
    card uses `parse_mode="HTML"`. `phone` is digits-only by Pydantic validator
    so it's safe; we still escape to be defensive (zero cost on digit strings).
    """
    import html as _html

    from libs.templates.phone_block import format_phone_markers

    markers = format_phone_markers(p, show_star=show_star)
    suffix = f" {markers}" if markers else ""
    lines = [f"  {index}. {_html.escape(p.phone)}{suffix}"]
    if p.has_telegram and p.telegram_username:
        lines.append(f"     TG: @{_html.escape(p.telegram_username)}")
    return lines


def format_card_header(contact: Contact, phones: list[ContactPhone]) -> str:  # noqa: C901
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
    if age := display_age(contact):
        # fix-2 ledger 12 sweep: pluralised AND bilingual (templates.md §11).
        suffix = _t(ru=_plural_ru(age, "год", "года", "лет"), uz="yosh")
        lines.append(f"👩 {name}, {age} {suffix}")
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
            lines.extend(_format_phone_row(p, i, show_star=contact.has_uz_phone))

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
