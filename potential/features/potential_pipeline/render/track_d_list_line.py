"""Track D list-mode line with relative suffix."""

from __future__ import annotations

from datetime import date

from potential.features.potential_pipeline.render.weekday import (
    format_date_with_relative,
)
from potential.models.track_state import DifTrackState


def build_track_d_list_line(state: DifTrackState, today: date) -> str:
    if state.flight_phase == "rescheduled" and state.flight_date is not None:
        return format_date_with_relative("✈️", state.flight_date, today)
    if state.dif_phase == "rescheduled" and state.dif_date is not None:
        return format_date_with_relative("💉", state.dif_date, today)
    return ""
