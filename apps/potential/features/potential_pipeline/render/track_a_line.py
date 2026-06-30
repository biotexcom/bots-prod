from __future__ import annotations

from datetime import date, timedelta

from apps.potential.common.constants import COKE_COURSE_DAYS
from apps.potential.features.potential_pipeline.render.action_icon import ActionIcon
from apps.potential.features.potential_pipeline.render.track_line import (
    TrackLine,
    status_circle,
)
from apps.potential.features.potential_pipeline.render.weekday import (
    format_date_with_relative,
    format_day_month_short,
    format_relative_suffix,
)
from apps.potential.features.potential_pipeline.templates.period_templates import (
    CokeStopTemplates,
)
from apps.potential.models.period_enums import CokeKind, PeriodKind
from apps.potential.models.track_state import CokeState, PeriodState
from libs.core.timezone import business_today


def _period_success_line(
    period_date: date, today: date, full_ru: str = "", full_uz: str = ""
) -> TrackLine:
    date_str = format_day_month_short(period_date, today=today)
    return TrackLine(
        sort_date=period_date,
        text=f"🟢 {ActionIcon.PERIOD.value} {date_str}",
        full_ru=full_ru,
        full_uz=full_uz,
    )


def build_coke_track_line(
    coke: CokeState,
    today: date,
    *,
    prev_close: str | None = None,
) -> TrackLine | None:
    if coke.coke_start is None:
        return None
    total = COKE_COURSE_DAYS * (1 + coke.extension_count)
    end_day = coke.coke_start + timedelta(days=total - 1)
    date_str = format_day_month_short(end_day, today=today)
    display_day = min(coke.coke_day, total)
    counter = f"{display_day}/{total}"
    circle = status_circle(end_day, today, prev_close)
    if coke.coke_day > total:
        overdue = coke.coke_day - total
        suffix = format_relative_suffix(-overdue)
        text = f"{circle} {ActionIcon.COKE.value} {date_str} {counter} {suffix}"
    else:
        text = f"{circle} {ActionIcon.COKE.value} {date_str} {counter}"
    return TrackLine(
        sort_date=end_day,
        text=text,
        full_ru=coke.full_ru,
        full_uz=coke.full_uz,
    )


def build_coke_lines(coke: CokeState, today: date) -> list[TrackLine]:
    if coke.kind == CokeKind.EMPTY:
        return []

    if coke.kind == CokeKind.ACTIVE:
        line = build_coke_track_line(coke, today)
        return [line] if line else []

    if coke.kind == CokeKind.FINISHED:
        if coke.closed_at is None:
            return []
        total = COKE_COURSE_DAYS * (1 + coke.extension_count)
        actual_days = (
            max(0, (coke.closed_at - coke.coke_start).days + 1)
            if coke.coke_start
            else total
        )
        counter = f"{min(actual_days, total)}/{total}"
        date_str = format_day_month_short(coke.closed_at, today=today)
        return [
            TrackLine(
                sort_date=coke.closed_at,
                text=f"🟢 {ActionIcon.COKE.value} {date_str} {counter}",
                full_ru=coke.full_ru,
                full_uz=coke.full_uz,
            )
        ]

    if coke.kind == CokeKind.STOPPED:
        if coke.closed_at is None:
            return []
        total = COKE_COURSE_DAYS * (1 + coke.extension_count)
        counter_str = f" {coke.coke_total_days}/{total}"
        day_str = format_day_month_short(coke.closed_at, today=today)
        if coke.closed_auto_trigger == "dif_injected":
            # DIF auto-stop: green + synthesized reason. _t resolves to the
            # manager's current language; the same string goes into both slots
            # so the lang-picking accordion returns it regardless.
            reason = CokeStopTemplates.auto_stop_reason("dif_injected")
            return [
                TrackLine(
                    sort_date=coke.closed_at,
                    text=f"🟢 {ActionIcon.COKE.value} {day_str}{counter_str}",
                    full_ru=reason,
                    full_uz=reason,
                )
            ]
        return [
            TrackLine(
                sort_date=coke.closed_at,
                text=f"❌ {ActionIcon.COKE.value} {day_str}{counter_str}",
                full_ru=coke.full_ru,
                full_uz=coke.full_uz,
            )
        ]

    return []


def build_period_lines(period: PeriodState, today: date) -> list[TrackLine]:
    if period.kind == PeriodKind.EMPTY:
        return []

    icon = ActionIcon.PERIOD.value

    if period.kind == PeriodKind.WAITING:
        if period.expected is None:
            return []
        circle = status_circle(period.expected, today)
        return [
            TrackLine(
                sort_date=period.expected,
                text=(
                    f"{circle} "
                    f"{format_date_with_relative(icon, period.expected, today)}"
                ),
                full_ru=period.full_ru,
                full_uz=period.full_uz,
            )
        ]

    if period.kind == PeriodKind.STARTED:
        if period.period_date is None:
            return []
        return [
            _period_success_line(
                period.period_date, today, period.full_ru, period.full_uz
            )
        ]

    if period.kind == PeriodKind.CANCELLED:
        if period.closed_at is None:
            return []
        date_str = format_day_month_short(period.closed_at, today=today)
        return [
            TrackLine(
                sort_date=period.closed_at,
                text=f"❌ {icon} {date_str}",
                full_ru=period.full_ru,
                full_uz=period.full_uz,
            )
        ]

    return []


def build_track_a_lines(
    period: PeriodState,
    coke: CokeState,
    today: date | None = None,
) -> list[TrackLine]:
    if today is None:
        today = business_today()
    return build_period_lines(period, today) + build_coke_lines(coke, today)
