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
from potential.models.enums import ReasonCode, TrackStateKind
from potential.models.track_state import PeriodTrackState

_COKE_TOTAL: int = 21


def _period_success_line(period_date: date, today: date) -> TrackLine:
    return TrackLine(
        sort_date=period_date,
        text=f"🟢 🌙 {format_day_month_short(period_date, today=today)}",
    )


def build_coke_track_line(state: PeriodTrackState, today: date) -> TrackLine | None:
    if state.coke_start is None:
        return None
    end_day = state.coke_start + timedelta(days=20)
    date_str = format_day_month_short(end_day, today=today)
    display_day = min(state.coke_day, _COKE_TOTAL)
    counter = f"{display_day}/{_COKE_TOTAL}"
    circle = status_circle(end_day, today)
    if state.coke_day > _COKE_TOTAL:
        overdue = state.coke_day - _COKE_TOTAL
        suffix = format_relative_suffix(-overdue)
        text = f"{circle} 💊 {date_str} {counter} {suffix}"
    else:
        text = f"{circle} 💊 {date_str} {counter}"
    return TrackLine(sort_date=end_day, text=text)


def build_track_a_lines(
    state: PeriodTrackState,
    today: date | None = None,
) -> list[TrackLine]:
    if today is None:
        today = business_today()
    if state.kind == TrackStateKind.EMPTY:
        return []

    if state.kind == TrackStateKind.WAITING_PERIOD and state.expected is not None:
        circle = status_circle(state.expected, today)
        return [
            TrackLine(
                sort_date=state.expected,
                text=(
                    f"{circle} {format_date_with_relative('🌙', state.expected, today)}"
                ),
            )
        ]

    if state.kind == TrackStateKind.WAITING_COKE and state.period_date is not None:
        return [_period_success_line(state.period_date, today)]

    if state.kind == TrackStateKind.COKE_ACTIVE:
        lines: list[TrackLine] = []
        if state.period_date is not None:
            lines.append(_period_success_line(state.period_date, today))
        coke = build_coke_track_line(state, today)
        if coke:
            lines.append(coke)
        return lines

    if state.kind == TrackStateKind.CLOSED_SUCCESS and state.closed_at is not None:
        lines = []
        if state.period_date is not None:
            lines.append(_period_success_line(state.period_date, today))
        date_str = format_day_month_short(state.closed_at, today=today)
        actual_days = (
            (state.closed_at - state.coke_start).days + 1
            if state.coke_start
            else _COKE_TOTAL
        )
        counter = f"{min(actual_days, _COKE_TOTAL)}/{_COKE_TOTAL}"
        lines.append(
            TrackLine(
                sort_date=state.closed_at,
                text=f"🟢 💊 {date_str} {counter}",
            )
        )
        return lines

    if state.kind == TrackStateKind.CLOSED_NEGATIVE and state.closed_at is not None:
        if state.closed_reason_code == ReasonCode.STOPPED_COKE.value:
            lines = []
            if state.period_date is not None:
                lines.append(_period_success_line(state.period_date, today))
            lines.append(
                TrackLine(
                    sort_date=state.closed_at,
                    text=f"❌ 💊 {format_day_month_short(state.closed_at, today=today)}",  # noqa: E501
                    full_ru=state.full_ru,
                    full_uz=state.full_uz,
                )
            )
            return lines
        if state.closed_reason_code == ReasonCode.PERIOD_CANCELLED.value:
            return [
                TrackLine(
                    sort_date=state.closed_at,
                    text=f"❌ 🌙 {format_day_month_short(state.closed_at, today=today)}",  # noqa: E501
                    full_ru=state.full_ru,
                    full_uz=state.full_uz,
                )
            ]

    return []


def build_track_a_line(state: PeriodTrackState) -> str:
    lines = build_track_a_lines(state)
    return "\n".join(tl.text for tl in lines)
