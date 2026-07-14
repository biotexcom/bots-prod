"""Render lines for the Doctor 2nd entity (Phase S36)."""

from __future__ import annotations

from datetime import date

from apps.potential.features.potential_pipeline.render.action_icon import ActionIcon
from apps.potential.features.potential_pipeline.render.track_line import (
    TrackLine,
    build_doctor_wait_line,
    status_circle,
)
from apps.potential.features.potential_pipeline.render.weekday import (
    format_date_with_relative,
    format_day_month_short,
)
from apps.potential.models.doctor_2nd_state import Doctor2ndState
from apps.potential.models.enums import TrackBStageKind


def build_doctor_2nd_lines(state: Doctor2ndState, today: date) -> list[TrackLine]:
    if state.kind == TrackBStageKind.EMPTY:
        return []

    if (
        state.kind == TrackBStageKind.ACTIVE
        and state.awaiting_conclusion
        and state.sent_on is not None
    ):
        # ф4: the conveyor blue «ждём заключение» wait (SENT_TO_DOCTOR fold).
        return [
            build_doctor_wait_line(state.sent_on, ActionIcon.DOCTOR_2ND.value, today)
        ]

    if state.kind == TrackBStageKind.ACTIVE and state.scheduled_date is not None:
        circle = status_circle(state.scheduled_date, today)
        fmt = format_date_with_relative(
            ActionIcon.DOCTOR_2ND.value, state.scheduled_date, today, warn=True
        )
        # Reschedule reason quoted only after a reschedule (analyses pattern).
        return [
            TrackLine(
                sort_date=state.scheduled_date,
                text=f"{circle} {fmt}",
                full_ru=state.full_ru if state.extension_count > 0 else "",
                full_uz=state.full_uz if state.extension_count > 0 else "",
            )
        ]

    if state.kind == TrackBStageKind.CLOSED_SUCCESS:
        d = state.closed_at or state.scheduled_date
        if d is None:
            return []
        fmt = format_day_month_short(d, today=today)
        return [TrackLine(sort_date=d, text=f"🟢 {ActionIcon.DOCTOR_2ND.value} {fmt}")]

    if state.kind == TrackBStageKind.CLOSED_NEGATIVE:
        d = state.closed_at or state.scheduled_date
        if d is None:
            return []
        fmt = format_day_month_short(d, today=today)
        return [
            TrackLine(
                sort_date=d,
                text=f"🔴 {ActionIcon.DOCTOR_2ND.value} {fmt}",
                full_ru=state.donor_full_ru,
                full_uz=state.donor_full_uz,
            )
        ]

    return []
