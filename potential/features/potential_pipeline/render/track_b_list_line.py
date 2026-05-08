"""Phase S19b — Track B list-mode line with relative suffix (§4)."""

from __future__ import annotations

from datetime import date

from libs.i18n import _t
from potential.features.potential_pipeline.render.weekday import (
    format_day_month_short,
    format_relative_suffix,
)
from potential.models.enums import TrackStateKind
from potential.models.track_state import AnalysisTrackState


def _with_relative(emoji: str, target: date, today: date) -> str:
    delta = (target - today).days
    if delta == 0:
        return _t(ru=f"{emoji} сегодня", uz=f"{emoji} bugun")
    date_str = format_day_month_short(target, today=today)
    suffix = format_relative_suffix(delta)
    return f"{emoji} {date_str} {suffix}"


def build_track_b_list_line(state: AnalysisTrackState, today: date) -> str:
    if state.kind == TrackStateKind.ANALYSIS_ACTIVE:
        if state.substage == "doctor_1st_waiting" and state.result_date is not None:
            return _with_relative("🥼", state.result_date, today)
        if state.appointment_date is not None:
            return _with_relative("🧪", state.appointment_date, today)
        return ""
    if state.kind == TrackStateKind.TREATMENT_ACTIVE:
        if state.treatment_end_date is not None:
            return _with_relative("🤒", state.treatment_end_date, today)
        return ""
    if state.kind == TrackStateKind.WAITING_DONOR_VERDICT:
        if state.donor_verdict_at is not None:
            return _with_relative("🥼🥼", state.donor_verdict_at, today)
        return ""
    return ""
