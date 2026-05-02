"""Pure formatter for the main-card Track A row.

Reused by:
- `render/main_card.py::_build_mode_body` (Режим 1 main card)
- `render/formatting.py::format_candidate_state_lines` (list rows)
- `tests/potential/features/potential_pipeline/render/test_track_a_line.py`

Returns a single-line (or two-line for closed-with-reason) bilingual string.
Reads `_lang_var` ContextVar; never mutates anything.
"""

from __future__ import annotations

from datetime import date, timedelta

from libs.i18n import _lang_var, _plural_ru, _plural_uz
from potential.features.potential_pipeline.render.weekday import format_day_month
from potential.features.potential_pipeline.templates.period_templates import (
    PeriodMainLineTemplates,
)
from potential.models.enums import ReasonCode, TrackStateKind
from potential.models.track_state import PeriodTrackState

_DD_MM_YYYY = "%d.%m.%Y"


def _fmt_date(d: date) -> str:
    return d.strftime(_DD_MM_YYYY)


def _days_word(n: int) -> str:
    if _lang_var.get() == "uz":
        return _plural_uz(n, "kun", "kun")
    return _plural_ru(n, "день", "дня", "дней")


def build_track_a_line(state: PeriodTrackState) -> str:
    """Return the single-line (or 2-line) Track A status for the main card."""
    if state.kind == TrackStateKind.EMPTY:
        return PeriodMainLineTemplates.empty()

    if state.kind == TrackStateKind.WAITING_PERIOD:
        assert state.expected is not None
        if state.overdue_days <= 0:
            return PeriodMainLineTemplates.waiting_in_time(
                expected_iso=_fmt_date(state.expected),
            )
        return PeriodMainLineTemplates.waiting_overdue(
            overdue_days_word=f"{state.overdue_days} {_days_word(state.overdue_days)}",
            expected_iso=_fmt_date(state.expected),
        )

    if state.kind == TrackStateKind.COKE_ACTIVE:
        assert state.coke_start is not None
        if 1 <= state.coke_day <= 21:
            return PeriodMainLineTemplates.coke_active(day=state.coke_day)
        # 22+ overdue: end day = start + 20 (= calendar day 21).
        end_iso = _fmt_date(state.coke_start + timedelta(days=20))
        return PeriodMainLineTemplates.coke_overdue(expected_end_iso=end_iso)

    if state.kind == TrackStateKind.CLOSED_SUCCESS:
        assert state.coke_start is not None
        assert state.closed_at is not None
        return PeriodMainLineTemplates.closed_success(
            start_iso=_fmt_date(state.coke_start),
            end_iso=_fmt_date(state.closed_at),
            days_word=f"{state.coke_total_days} {_days_word(state.coke_total_days)}",
        )

    if state.kind == TrackStateKind.CLOSED_NEGATIVE:
        # S13 §3.1: `closed_reason_*` IS the LLM-emitted `short_*` summary —
        # consumed directly as the «»-quoted token in the line.
        short = (
            state.closed_reason_uz
            if _lang_var.get() == "uz"
            else state.closed_reason_ru
        )
        if state.closed_reason_code == ReasonCode.STOPPED_COKE.value:
            assert state.coke_start is not None
            assert state.closed_at is not None
            days = state.coke_total_days
            return PeriodMainLineTemplates.closed_stopped(
                days_word=str(days),
                end_day_month=format_day_month(state.closed_at),
                short=short,
            )
        if state.closed_reason_code == ReasonCode.PERIOD_CANCELLED.value:
            assert state.expected is not None
            assert state.closed_at is not None
            return PeriodMainLineTemplates.closed_period_cancelled(
                cancelled_day_month=format_day_month(state.closed_at),
                short=short,
            )

    # Unknown -- fall back to empty placeholder. Should be unreachable per
    # compute_track_a's exhaustive kind set; defensive default keeps the UI
    # rendering instead of crashing the message.
    return PeriodMainLineTemplates.empty()
