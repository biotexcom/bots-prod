"""Pure formatter for the main-card Track B row (Phase S5).

Reused by:
- `render/main_card.py::_build_mode_body` (Mode 1 main card)
- `render/formatting.py::format_candidate_state_lines` (list rows)
- `tests/potential/features/potential_pipeline/test_track_b_line.py`

Returns a single-line (or two-line for closed-with-reason) bilingual string.
Reads `_lang_var` ContextVar; never mutates anything.

Truncates closed reason text to 30 characters per main-card.md "Обрезка
длинной причины".
"""

from __future__ import annotations

from datetime import date
from typing import Final

from libs.i18n import _lang_var
from potential.features.potential_pipeline.templates.analysis_templates import (
    AnalysisMainLineTemplates,
)
from potential.models.enums import ReasonCode, TrackStateKind
from potential.models.track_state import AnalysisTrackState

_DD_MM_YYYY: Final[str] = "%d.%m.%Y"
_REASON_MAX: Final[int] = 30


def _fmt_date(d: date) -> str:
    return d.strftime(_DD_MM_YYYY)


def _truncate(reason: str) -> str:
    if len(reason) > _REASON_MAX:
        return reason[:_REASON_MAX] + "..."
    return reason


def _localized_reason(state: AnalysisTrackState) -> str:
    return state.closed_reason_uz if _lang_var.get() == "uz" else state.closed_reason_ru


def build_track_b_line(state: AnalysisTrackState) -> str:
    """Return the single-line (or 2-line) Track B status for the main card."""
    if state.kind == TrackStateKind.EMPTY:
        return AnalysisMainLineTemplates.analyses_not_scheduled()

    if state.kind == TrackStateKind.ANALYSIS_ACTIVE:
        return _build_analysis_active_line(state)

    if state.kind == TrackStateKind.TREATMENT_ACTIVE:
        return _build_treatment_active_line(state)

    if state.kind == TrackStateKind.CLOSED_SUCCESS:
        return _build_closed_success_line(state)

    if state.kind == TrackStateKind.CLOSED_NEGATIVE:
        return _build_closed_negative_line(state)

    # Defensive default keeps the UI rendering instead of crashing.
    return AnalysisMainLineTemplates.analyses_not_scheduled()


def _build_analysis_active_line(state: AnalysisTrackState) -> str:
    is_retake = state.is_retake
    if state.submitted_at is not None:
        submitted_iso = _fmt_date(state.submitted_at)
        days = state.days_since_submit
        if days >= 5:
            return (
                AnalysisMainLineTemplates.retake_submitted_overdue(submitted_iso, days)
                if is_retake
                else AnalysisMainLineTemplates.analyses_submitted_overdue(
                    submitted_iso,
                    days,
                )
            )
        return (
            AnalysisMainLineTemplates.retake_submitted_wait_result(submitted_iso)
            if is_retake
            else AnalysisMainLineTemplates.analyses_submitted_wait_result(submitted_iso)
        )

    assert state.appointment_date is not None
    appt_iso = _fmt_date(state.appointment_date)
    if state.overdue_days > 0:
        return (
            AnalysisMainLineTemplates.retake_appointed_overdue(appt_iso)
            if is_retake
            else AnalysisMainLineTemplates.analyses_appointed_overdue(appt_iso)
        )
    return (
        AnalysisMainLineTemplates.retake_appointed_in_time(appt_iso)
        if is_retake
        else AnalysisMainLineTemplates.analyses_appointed_in_time(appt_iso)
    )


def _build_treatment_active_line(state: AnalysisTrackState) -> str:
    assert state.treatment_end_date is not None
    end_iso = _fmt_date(state.treatment_end_date)
    short = state.short_uz if _lang_var.get() == "uz" else state.short_ru
    if state.overdue_days > 0:
        return AnalysisMainLineTemplates.treatment_overdue(end_iso, short=short)
    return AnalysisMainLineTemplates.treatment_in_time(end_iso, short=short)


def _build_closed_success_line(state: AnalysisTrackState) -> str:
    if state.verdict == "ok" and state.submitted_at is not None:
        return AnalysisMainLineTemplates.closed_analyses_ok(
            _fmt_date(state.submitted_at),
        )
    return AnalysisMainLineTemplates.analyses_not_scheduled()


def _build_closed_negative_line(state: AnalysisTrackState) -> str:
    reason = _truncate(_localized_reason(state))
    rc = state.closed_reason_code
    if rc == ReasonCode.NO_SHOW.value and state.appointment_date is not None:
        return AnalysisMainLineTemplates.closed_analyses_no_show(
            _fmt_date(state.appointment_date),
            reason_truncated=reason,
        )
    if rc == ReasonCode.NOT_TREATED.value and state.treatment_end_date is not None:
        return AnalysisMainLineTemplates.closed_treatment_failed(
            _fmt_date(state.treatment_end_date),
            reason_truncated=reason,
        )
    if rc == ReasonCode.DOCTOR_REJECT.value:
        # Mode 3 normally replaces tracks with the rejection banner (compute_card_mode).
        # If we render here it's the safety fallback (e.g. a card_mode test that uses
        # only track state without finalization).
        date_iso = _fmt_date(state.closed_at) if state.closed_at is not None else ""
        return AnalysisMainLineTemplates.rejected_by_doctor(
            date_iso=date_iso,
            reason_truncated=reason,
        )
    return AnalysisMainLineTemplates.analyses_not_scheduled()
