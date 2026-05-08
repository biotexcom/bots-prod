"""Phase S18a — Track D list-mode line: active DIF/Flight only (design §2.6)."""

from __future__ import annotations

from datetime import date

from potential.features.potential_pipeline.render.weekday import format_day_month_short
from potential.models.track_state import DifTrackState


def build_track_d_list_line(state: DifTrackState, today: date) -> str:
    if state.flight_phase == "rescheduled" and state.flight_date is not None:
        return f"🎉 {format_day_month_short(state.flight_date, today=today)}"
    if state.dif_phase == "rescheduled" and state.dif_date is not None:
        return f"💉 {format_day_month_short(state.dif_date, today=today)}"
    return ""
