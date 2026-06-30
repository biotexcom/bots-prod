"""Track D list-mode line with relative suffix."""

from __future__ import annotations

from datetime import date

from apps.potential.features.potential_pipeline.render.action_icon import ActionIcon
from apps.potential.features.potential_pipeline.render.track_line import TrackLine
from apps.potential.features.potential_pipeline.render.weekday import (
    format_date_with_relative,
)
from apps.potential.models.track_state import DifTrackState


def build_track_d_list_line(state: DifTrackState, today: date) -> TrackLine | None:
    if state.flight_phase == "rescheduled" and state.flight_date is not None:
        text = format_date_with_relative(
            ActionIcon.FLIGHT.value, state.flight_date, today
        )
        return TrackLine(
            sort_date=state.flight_date,
            text=text,
            full_ru=state.flight_full_ru,
            full_uz=state.flight_full_uz,
        )
    if state.dif_phase == "rescheduled" and state.dif_date is not None:
        text = format_date_with_relative(ActionIcon.DIF.value, state.dif_date, today)
        return TrackLine(
            sort_date=state.dif_date,
            text=text,
            full_ru=state.dif_full_ru,
            full_uz=state.dif_full_uz,
        )
    return None
