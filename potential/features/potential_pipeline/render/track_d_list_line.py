"""Phase S19b — Track D list-mode line with relative suffix (§4)."""

from __future__ import annotations

from datetime import date

from libs.i18n import _t
from potential.features.potential_pipeline.render.weekday import (
    format_day_month_short,
    format_relative_suffix,
)
from potential.models.track_state import DifTrackState


def _with_relative(emoji: str, target: date, today: date) -> str:
    delta = (target - today).days
    if delta == 0:
        return _t(ru=f"{emoji} сегодня", uz=f"{emoji} bugun")
    date_str = format_day_month_short(target, today=today)
    suffix = format_relative_suffix(delta)
    return f"{emoji} {date_str} {suffix}"


def build_track_d_list_line(state: DifTrackState, today: date) -> str:
    if state.flight_phase == "rescheduled" and state.flight_date is not None:
        return _with_relative("🎉", state.flight_date, today)
    if state.dif_phase == "rescheduled" and state.dif_date is not None:
        return _with_relative("💉", state.dif_date, today)
    return ""
