"""Phase S19b — Track C list-mode line with relative suffix (§4)."""

from __future__ import annotations

from datetime import date

from libs.i18n import _t
from potential.features.potential_pipeline.render.weekday import (
    format_day_month_short,
    format_relative_suffix,
)
from potential.models.enums import TrackStateKind
from potential.models.track_state import OtherTrackState


def build_track_c_list_line(state: OtherTrackState, today: date) -> str:
    if state.kind != TrackStateKind.OTHER_ACTIVE:
        return ""
    if state.end_date is None:
        return "🔖"
    delta = (state.end_date - today).days
    if delta == 0:
        return _t(ru="🔖 сегодня", uz="🔖 bugun")
    date_str = format_day_month_short(state.end_date, today=today)
    suffix = format_relative_suffix(delta)
    return f"🔖 {date_str} {suffix}"
