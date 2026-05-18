from __future__ import annotations

from datetime import date, timedelta

from libs.common.time import business_today
from potential.features.potential_pipeline.render.track_line import (
    TrackLine,
    status_circle,
)
from potential.features.potential_pipeline.render.weekday import (
    format_date_with_relative,
    format_day_month_short,
    format_relative_suffix,
)
from potential.models.period_enums import CokeKind, PeriodKind
from potential.models.track_state import CokeState, PeriodState

_COKE_TOTAL: int = 21


def _period_success_line(
    period_date: date, today: date, full_ru: str = "", full_uz: str = ""
) -> TrackLine:
    return TrackLine(
        sort_date=period_date,
        text=f"🟢 🌙 {format_day_month_short(period_date, today=today)}",
        full_ru=full_ru,
        full_uz=full_uz,
    )


def build_coke_track_line(coke: CokeState, today: date) -> TrackLine | None:
    if coke.coke_start is None:
        return None
    total = _COKE_TOTAL * (1 + coke.extension_count)
    end_day = coke.coke_start + timedelta(days=total - 1)
    date_str = format_day_month_short(end_day, today=today)
    display_day = min(coke.coke_day, total)
    counter = f"{display_day}/{total}"
    circle = status_circle(end_day, today)
    if coke.coke_day > total:
        overdue = coke.coke_day - total
        suffix = format_relative_suffix(-overdue)
        text = f"{circle} 💊 {date_str} {counter} {suffix}"
    else:
        text = f"{circle} 💊 {date_str} {counter}"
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
        total = _COKE_TOTAL * (1 + coke.extension_count)
        actual_days = (
            (coke.closed_at - coke.coke_start).days + 1 if coke.coke_start else total
        )
        counter = f"{min(actual_days, total)}/{total}"
        date_str = format_day_month_short(coke.closed_at, today=today)
        return [
            TrackLine(
                sort_date=coke.closed_at,
                text=f"🟢 💊 {date_str} {counter}",
                full_ru=coke.full_ru,
                full_uz=coke.full_uz,
            )
        ]

    if coke.kind == CokeKind.STOPPED:
        if coke.closed_at is None:
            return []
        total = _COKE_TOTAL * (1 + coke.extension_count)
        counter_str = (
            f" {coke.coke_total_days}/{total}" if coke.coke_total_days > 0 else ""
        )
        day_str = format_day_month_short(coke.closed_at, today=today)
        return [
            TrackLine(
                sort_date=coke.closed_at,
                text=f"❌ 💊 {day_str}{counter_str}",
                full_ru=coke.full_ru,
                full_uz=coke.full_uz,
            )
        ]

    return []


def build_period_lines(period: PeriodState, today: date) -> list[TrackLine]:
    if period.kind == PeriodKind.EMPTY:
        return []

    if period.kind == PeriodKind.WAITING:
        if period.expected is None:
            return []
        circle = status_circle(period.expected, today)
        return [
            TrackLine(
                sort_date=period.expected,
                text=f"{circle} {format_date_with_relative('🌙', period.expected, today)}",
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
        return [
            TrackLine(
                sort_date=period.closed_at,
                text=f"❌ 🌙 {format_day_month_short(period.closed_at, today=today)}",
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
    if period.kind == PeriodKind.EMPTY and coke.kind == CokeKind.EMPTY:
        return []

    if period.kind == PeriodKind.WAITING and period.expected is not None:
        circle = status_circle(period.expected, today)
        return [
            TrackLine(
                sort_date=period.expected,
                text=(
                    f"{circle} {format_date_with_relative('🌙', period.expected, today)}"
                ),
                full_ru=period.full_ru,
                full_uz=period.full_uz,
            )
        ]

    if (
        period.kind == PeriodKind.STARTED
        and coke.kind == CokeKind.EMPTY
        and period.period_date is not None
    ):
        return [
            _period_success_line(
                period.period_date,
                today,
                period.full_ru,
                period.full_uz,
            )
        ]

    if coke.kind == CokeKind.ACTIVE:
        lines: list[TrackLine] = []
        if period.period_date is not None:
            lines.append(
                _period_success_line(
                    period.period_date,
                    today,
                    period.full_ru,
                    period.full_uz,
                )
            )
        coke_line = build_coke_track_line(coke, today)
        if coke_line:
            lines.append(coke_line)
        return lines

    if coke.kind == CokeKind.FINISHED and coke.closed_at is not None:
        lines = []
        if period.period_date is not None:
            lines.append(
                _period_success_line(
                    period.period_date,
                    today,
                    period.full_ru,
                    period.full_uz,
                )
            )
        date_str = format_day_month_short(coke.closed_at, today=today)
        total = _COKE_TOTAL * (1 + coke.extension_count)
        actual_days = (
            (coke.closed_at - coke.coke_start).days + 1 if coke.coke_start else total
        )
        counter = f"{min(actual_days, total)}/{total}"
        lines.append(
            TrackLine(
                sort_date=coke.closed_at,
                text=f"🟢 💊 {date_str} {counter}",
                full_ru=coke.full_ru,
                full_uz=coke.full_uz,
            )
        )
        return lines

    if coke.kind == CokeKind.STOPPED and coke.closed_at is not None:
        lines = []
        if period.period_date is not None:
            lines.append(
                _period_success_line(
                    period.period_date,
                    today,
                    period.full_ru,
                    period.full_uz,
                )
            )
        total = _COKE_TOTAL * (1 + coke.extension_count)
        counter_str = (
            f" {coke.coke_total_days}/{total}" if coke.coke_total_days > 0 else ""
        )
        day_str = format_day_month_short(coke.closed_at, today=today)
        lines.append(
            TrackLine(
                sort_date=coke.closed_at,
                text=f"❌ 💊 {day_str}{counter_str}",
                full_ru=coke.full_ru,
                full_uz=coke.full_uz,
            )
        )
        return lines

    if period.kind == PeriodKind.CANCELLED and period.closed_at is not None:
        lines = [
            TrackLine(
                sort_date=period.closed_at,
                text=f"❌ 🌙 {format_day_month_short(period.closed_at, today=today)}",
                full_ru=period.full_ru,
                full_uz=period.full_uz,
            )
        ]
        if coke.kind == CokeKind.FINISHED and coke.coke_start is not None:
            coke_closed = period.closed_at
            date_str = format_day_month_short(coke_closed, today=today)
            total = _COKE_TOTAL * (1 + coke.extension_count)
            actual_days = (coke_closed - coke.coke_start).days + 1
            counter = f"{min(actual_days, total)}/{total}"
            lines.append(
                TrackLine(
                    sort_date=coke_closed,
                    text=f"🟢 💊 {date_str} {counter}",
                    full_ru=coke.full_ru,
                    full_uz=coke.full_uz,
                )
            )
        elif coke.kind == CokeKind.STOPPED and coke.coke_start is not None:
            coke_closed = period.closed_at
            date_str = format_day_month_short(coke_closed, today=today)
            total = _COKE_TOTAL * (1 + coke.extension_count)
            counter_str = (
                f" {coke.coke_total_days}/{total}" if coke.coke_total_days > 0 else ""
            )
            lines.append(
                TrackLine(
                    sort_date=coke_closed,
                    text=f"❌ 💊 {date_str}{counter_str}",
                    full_ru=coke.full_ru,
                    full_uz=coke.full_uz,
                )
            )
        return lines

    return []


def build_track_a_line(period: PeriodState, coke: CokeState) -> str:
    lines = build_track_a_lines(period, coke)
    return "\n".join(tl.text for tl in lines)
