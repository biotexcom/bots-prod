"""Phase S18a — Track A list-mode line with absolute dates (design §2.6)."""

from __future__ import annotations

from datetime import date, timedelta

from potential.features.potential_pipeline.render.weekday import format_day_month_short
from potential.models.enums import TrackStateKind
from potential.models.track_state import PeriodTrackState


def build_track_a_list_line(state: PeriodTrackState, today: date) -> str:
    if state.kind == TrackStateKind.WAITING_PERIOD and state.expected is not None:
        return f"🌙 {format_day_month_short(state.expected, today=today)}"
    if state.kind == TrackStateKind.COKE_ACTIVE and state.coke_start is not None:
        end_day = state.coke_start + timedelta(days=20)
        return f"💊 {format_day_month_short(end_day, today=today)}"
    return ""
