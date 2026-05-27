"""Track B list-mode line with relative suffix."""

from __future__ import annotations

from datetime import date

from potential.features.potential_pipeline.render.track_line import TrackLine
from potential.features.potential_pipeline.render.weekday import (
    format_date_with_relative,
)
from potential.models.enums import TrackBStageKind, TrackStateKind
from potential.models.track_state import AnalysisTrackState


def build_track_b_list_line(state: AnalysisTrackState, today: date) -> TrackLine | None:
    if state.kind == TrackStateKind.TREATMENT_ACTIVE:
        if state.treatment_end_date is not None:
            text = format_date_with_relative("🤒", state.treatment_end_date, today)
            return TrackLine(
                sort_date=state.treatment_end_date,
                text=text,
                full_ru=state.full_ru,
                full_uz=state.full_uz,
            )
        return None
    if state.kind == TrackStateKind.ANALYSIS_ACTIVE:
        if (
            state.substage == "doctor_1st_waiting"
            or state.doctor_1st_kind == TrackBStageKind.ACTIVE
        ) and state.doctor_1st_date is not None:
            text = format_date_with_relative("🥼", state.doctor_1st_date, today)
            return TrackLine(sort_date=state.doctor_1st_date, text=text)
        if state.appointment_date is not None:
            text = format_date_with_relative("🧪", state.appointment_date, today)
            full_ru = state.full_ru if state.extension_count > 0 else ""
            full_uz = state.full_uz if state.extension_count > 0 else ""
            return TrackLine(
                sort_date=state.appointment_date,
                text=text,
                full_ru=full_ru,
                full_uz=full_uz,
            )
        return None
    if state.kind == TrackStateKind.WAITING_DONOR_VERDICT:
        if state.donor_verdict_at is not None:
            text = format_date_with_relative("🥼🥼", state.donor_verdict_at, today)
            return TrackLine(
                sort_date=state.donor_verdict_at,
                text=text,
                full_ru=state.donor_full_ru,
                full_uz=state.donor_full_uz,
            )
        return None
    return build_non_treatment_b_line(state, today)


def build_non_treatment_b_line(
    state: AnalysisTrackState, today: date
) -> TrackLine | None:
    if (
        state.doctor_1st_kind == TrackBStageKind.ACTIVE
        and state.doctor_1st_date is not None
    ):
        return TrackLine(
            sort_date=state.doctor_1st_date,
            text=format_date_with_relative("🥼", state.doctor_1st_date, today),
        )
    if (
        state.doctor_2nd_kind == TrackBStageKind.ACTIVE
        and state.donor_verdict_at is not None
    ):
        return TrackLine(
            sort_date=state.donor_verdict_at,
            text=format_date_with_relative("🥼🥼", state.donor_verdict_at, today),
        )
    if (
        state.analyses_kind == TrackBStageKind.ACTIVE
        and state.appointment_date is not None
    ):
        return TrackLine(
            sort_date=state.appointment_date,
            text=format_date_with_relative("🧪", state.appointment_date, today),
        )
    return None
