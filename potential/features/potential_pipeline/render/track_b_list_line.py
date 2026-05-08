"""Phase S18a — Track B list-mode line with absolute dates (design §2.6)."""

from __future__ import annotations

from datetime import date

from potential.features.potential_pipeline.render.weekday import format_day_month_short
from potential.models.enums import TrackStateKind
from potential.models.track_state import AnalysisTrackState


def build_track_b_list_line(state: AnalysisTrackState, today: date) -> str:
    if state.kind == TrackStateKind.ANALYSIS_ACTIVE:
        if state.substage == "doctor_1st_waiting" and state.result_date is not None:
            return f"🥼 {format_day_month_short(state.result_date, today=today)}"
        if state.appointment_date is not None:
            return f"🧪 {format_day_month_short(state.appointment_date, today=today)}"
        return ""
    if state.kind == TrackStateKind.TREATMENT_ACTIVE:
        if state.treatment_end_date is not None:
            return f"🤒 {format_day_month_short(state.treatment_end_date, today=today)}"
        return ""
    if state.kind == TrackStateKind.WAITING_DONOR_VERDICT:
        if state.donor_verdict_at is not None:
            return f"🥼🥼 {format_day_month_short(state.donor_verdict_at, today=today)}"
        return ""
    return ""
