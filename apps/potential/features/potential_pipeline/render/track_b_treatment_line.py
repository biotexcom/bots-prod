"""Render lines for the Treatment entity (Phase S36)."""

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
from apps.potential.models.enums import TrackBStageKind
from apps.potential.models.treatment_state import TreatmentState


def build_treatment_lines(state: TreatmentState, today: date) -> list[TrackLine]:
    if state.kind == TrackBStageKind.EMPTY:
        return []

    if state.kind == TrackBStageKind.ACTIVE and state.treatment_end_date is not None:
        circle = status_circle(state.treatment_end_date, today)
        fmt = format_date_with_relative(
            ActionIcon.TREATMENT.value, state.treatment_end_date, today
        )
        return [
            TrackLine(
                sort_date=state.treatment_end_date,
                text=f"{circle} {fmt}",
                full_ru=state.full_ru,
                full_uz=state.full_uz,
            )
        ]

    if state.kind == TrackBStageKind.CLOSED_SUCCESS:
        d = state.closed_at or state.treatment_end_date
        if d is None:
            return []
        fmt = format_day_month_short(d, today=today)
        return [
            TrackLine(
                sort_date=d,
                text=f"🟢 {ActionIcon.TREATMENT.value} {fmt}",
                full_ru=state.full_ru,
                full_uz=state.full_uz,
            )
        ]

    if state.kind == TrackBStageKind.CLOSED_NEGATIVE:
        d = state.closed_at or state.treatment_end_date
        if d is None:
            return []
        fmt = format_day_month_short(d, today=today)
        return [
            TrackLine(
                sort_date=d,
                text=f"❌ {ActionIcon.TREATMENT.value} {fmt}",
                full_ru=state.full_ru,
                full_uz=state.full_uz,
            )
        ]

    return []
