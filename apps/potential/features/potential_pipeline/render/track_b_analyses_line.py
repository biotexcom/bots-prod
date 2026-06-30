"""Render lines for the Analyses entity (Phase S36)."""

from __future__ import annotations

from datetime import date

from apps.potential.features.potential_pipeline.render.action_icon import ActionIcon
from apps.potential.features.potential_pipeline.render.track_line import (
    TrackLine,
    status_circle,
)
from apps.potential.features.potential_pipeline.render.weekday import (
    format_date_with_relative,
    format_day_month_short,
)
from apps.potential.models.analyses_state import AnalysesState
from apps.potential.models.enums import TrackBStageKind


def build_analyses_lines(state: AnalysesState, today: date) -> list[TrackLine]:
    if state.kind == TrackBStageKind.EMPTY:
        return []

    if state.kind == TrackBStageKind.ACTIVE and state.appointment_date is not None:
        circle = status_circle(state.appointment_date, today)
        fmt = format_date_with_relative(
            ActionIcon.ANALYSES.value, state.appointment_date, today
        )
        return [
            TrackLine(
                sort_date=state.appointment_date,
                text=f"{circle} {fmt}",
                full_ru=state.full_ru if state.extension_count > 0 else "",
                full_uz=state.full_uz if state.extension_count > 0 else "",
            )
        ]

    if state.kind == TrackBStageKind.CLOSED_SUCCESS:
        d = state.closed_at or state.appointment_date
        if d is None:
            return []
        fmt = format_day_month_short(d, today=today)
        return [
            TrackLine(
                sort_date=d,
                text=f"🟢 {ActionIcon.ANALYSES.value} {fmt}",
                full_ru=state.full_ru,
                full_uz=state.full_uz,
            )
        ]

    if state.kind == TrackBStageKind.CLOSED_NEGATIVE:
        d = state.appointment_date or state.closed_at
        if d is None:
            return []
        fmt = format_day_month_short(d, today=today)
        return [
            TrackLine(
                sort_date=d,
                text=f"❌ {ActionIcon.ANALYSES.value} {fmt}",
                full_ru=state.full_ru,
                full_uz=state.full_uz,
            )
        ]

    return []
