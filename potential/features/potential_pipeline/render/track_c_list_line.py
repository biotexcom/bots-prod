"""Track C list-mode line: 🔖 + absolute date (design §2.3, §2.6)."""

from __future__ import annotations

from datetime import date

from potential.features.potential_pipeline.render.weekday import format_day_month_short
from potential.models.enums import TrackStateKind
from potential.models.track_state import OtherTrackState


def build_track_c_list_line(state: OtherTrackState, today: date) -> str:
    if state.kind != TrackStateKind.OTHER_ACTIVE:
        return ""
    if state.end_date is None:
        return "🔖"
    return f"🔖 {format_day_month_short(state.end_date, today=today)}"
