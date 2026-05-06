"""Phase S14 §7.6 + Rule 10 — Track B track-line for main card.

Y-format dispatcher driven by `(kind, substage)`:

    EMPTY                                       → ""
    ANALYSIS_ACTIVE  + appointment              → 🧪 <b>Анализы</b> {day_month}
    ANALYSIS_ACTIVE  + doctor_1st_waiting       → 🥼 <b>1-й врач</b> {day_month}
    TREATMENT_ACTIVE                            → 🤒 <b>Лечение</b> {day_month}
                                                  «{short}»
    WAITING_DONOR_VERDICT + donor_2nd_waiting   → 🥼🥼 <b>2-й врач</b> {day_month}
    CLOSED_SUCCESS   + doctor_1st               → ✅ <b>1-й врач</b> {day_month}
    CLOSED_SUCCESS   + doctor_2nd  (verdict=ok) → ✅ <b>2-й врач</b> {day_month}
    CLOSED_SUCCESS   + doctor_2nd  (verdict=rejected)
                                                → ❌ <b>2-й врач</b> {day_month}
                                                  «{donor_short}»
    CLOSED_NEGATIVE  + appointment              → ❌ <b>Анализы</b> {day_month}
                                                  «{short}»
    CLOSED_NEGATIVE  + doctor_1st               → ❌ <b>1-й врач</b> {day_month}
                                                  «{short}»
    CLOSED_NEGATIVE  + treatment                → ❌ <b>Лечение</b> {day_month}
                                                  «{short}»

Date selection per state:
* ANALYSIS_ACTIVE substage=appointment       → `appointment_date`
* ANALYSIS_ACTIVE substage=doctor_1st_waiting → `submitted_at`
* TREATMENT_ACTIVE                           → `treatment_end_date`
* WAITING_DONOR_VERDICT                      → `donor_verdict_at`
* CLOSED_NEGATIVE substage=appointment       → `appointment_date`
* CLOSED_NEGATIVE substage=treatment         → `treatment_end_date`
* CLOSED_*       substage=doctor_1st         → `closed_at`
* CLOSED_SUCCESS substage=doctor_2nd         → `closed_at`

Trainee-supplied `short_*` is HTML-escaped here. The `<blockquote>{full_*}`
accordion is appended by the main-card body builder, NOT this module.
"""

from __future__ import annotations

import html as _html

from libs.i18n import _lang_var
from potential.features.potential_pipeline.render.weekday import format_day_month
from potential.features.potential_pipeline.templates.analysis_templates import (
    AnalysisMainLineTemplates,
)
from potential.models.enums import TrackStateKind
from potential.models.track_state import AnalysisTrackState


def _short(state: AnalysisTrackState) -> str:
    """Pick localized short and HTML-escape — line builder's responsibility."""
    is_uz = _lang_var.get() == "uz"
    if state.kind == TrackStateKind.TREATMENT_ACTIVE:
        raw = state.short_uz if is_uz else state.short_ru
    elif (
        state.kind == TrackStateKind.CLOSED_SUCCESS
        and state.substage == "doctor_2nd"
        and state.verdict == "rejected"
    ):
        raw = state.donor_short_uz if is_uz else state.donor_short_ru
    else:
        raw = state.closed_reason_uz if is_uz else state.closed_reason_ru
    return _html.escape(raw or "")


def build_track_b_line(state: AnalysisTrackState) -> str:
    """Y-format Track B track-line — see module docstring for the catalog."""
    if state.kind == TrackStateKind.EMPTY:
        return ""

    if state.kind == TrackStateKind.WAITING_DONOR_VERDICT:
        if (
            state.substage == "donor_2nd_waiting"
            and state.donor_verdict_at is not None
        ):
            return AnalysisMainLineTemplates.track_b_doctor_2nd_waiting(
                day_month=format_day_month(state.donor_verdict_at),
            )
        return ""

    if state.kind == TrackStateKind.ANALYSIS_ACTIVE:
        if state.substage == "doctor_1st_waiting" and state.submitted_at is not None:
            return AnalysisMainLineTemplates.track_b_doctor_1st_waiting(
                day_month=format_day_month(state.submitted_at),
            )
        if state.substage == "appointment" and state.appointment_date is not None:
            return AnalysisMainLineTemplates.track_b_appointment(
                day_month=format_day_month(state.appointment_date),
            )
        return ""

    if state.kind == TrackStateKind.TREATMENT_ACTIVE and state.treatment_end_date:
        return AnalysisMainLineTemplates.track_b_treatment_active(
            day_month=format_day_month(state.treatment_end_date),
            short=_short(state),
        )

    if state.kind == TrackStateKind.CLOSED_SUCCESS:
        if state.substage == "doctor_1st" and state.closed_at is not None:
            return AnalysisMainLineTemplates.track_b_closed_doctor_1st_ok(
                day_month=format_day_month(state.closed_at),
            )
        if state.substage == "doctor_2nd" and state.closed_at is not None:
            if state.verdict == "rejected":
                return AnalysisMainLineTemplates.track_b_closed_doctor_2nd_rejected(
                    day_month=format_day_month(state.closed_at),
                    short=_short(state),
                )
            return AnalysisMainLineTemplates.track_b_closed_doctor_2nd_ok(
                day_month=format_day_month(state.closed_at),
            )
        return ""

    if state.kind == TrackStateKind.CLOSED_NEGATIVE:
        if state.substage == "appointment" and state.appointment_date is not None:
            return AnalysisMainLineTemplates.track_b_closed_appointment_no_show(
                day_month=format_day_month(state.appointment_date),
                short=_short(state),
            )
        if state.substage == "doctor_1st" and state.closed_at is not None:
            return AnalysisMainLineTemplates.track_b_closed_doctor_1st_rejected(
                day_month=format_day_month(state.closed_at),
                short=_short(state),
            )
        if state.substage == "treatment" and state.treatment_end_date is not None:
            return AnalysisMainLineTemplates.track_b_closed_treatment_failed(
                day_month=format_day_month(state.treatment_end_date),
                short=_short(state),
            )
        return ""

    return ""
