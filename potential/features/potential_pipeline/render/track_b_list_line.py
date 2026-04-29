"""Phase S11 — Track B list-mode line with relative dates (spec §1.4)."""

from __future__ import annotations

from datetime import date

from libs.i18n import _t
from potential.features.potential_pipeline.render.relative_date import (
    days_word,
    relative_date_phrase,
)
from potential.models.enums import TrackStateKind
from potential.models.track_state import AnalysisTrackState


def build_track_b_list_line(state: AnalysisTrackState, today: date) -> str:
    if state.kind == TrackStateKind.ANALYSIS_ACTIVE:
        if state.submitted_at is not None and state.days_since_submit > 0:
            n = state.days_since_submit
            return _t(
                ru=f"🧪 {n} {days_word(n)} без результата",
                uz=f"🧪 {n} {days_word(n)} natija yo'q",
            )
        if state.appointment_date is not None:
            offset = (state.appointment_date - today).days
            if offset >= 0:
                return _t(
                    ru=f"🧪 анализы {relative_date_phrase(offset)}",
                    uz=f"🧪 tahlillar {relative_date_phrase(offset)}",
                )
            n = -offset
            return _t(
                ru=f"🧪 не пришла {n} {days_word(n)} назад",
                uz=f"🧪 {n} {days_word(n)} oldin kelmagan",
            )

    if (
        state.kind == TrackStateKind.TREATMENT_ACTIVE
        and state.treatment_end_date is not None
    ):
        offset = (state.treatment_end_date - today).days
        if offset >= 0:
            n = offset
            return _t(
                ru=f"🤒 лечение ещё {n} {days_word(n)}",
                uz=f"🤒 davolanish yana {n} {days_word(n)}",
            )
        n = -offset
        return _t(
            ru=f"🤒 закончилось {n} {days_word(n)} назад",
            uz=f"🤒 {n} {days_word(n)} oldin tugadi",
        )

    return ""
