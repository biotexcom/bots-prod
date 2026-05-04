"""Phase S14 §7.6 + Rule 1 + Rule 2 — Track A track-line for main card.

Y-format dispatcher:

    EMPTY                              → ""               (rendered nothing)
    WAITING_PERIOD active or overdue   → 🌙 <b>Месячные</b> {DD месяц}
    COKE_ACTIVE                        → 💊 <b>Коки</b> {DD месяц}
    CLOSED_SUCCESS coke (finished)     → ✅ <b>Коки</b> {DD месяц}
    CLOSED_NEGATIVE coke (stopped)     → ❌ <b>Коки</b> {DD месяц}
                                          «{short}»
    CLOSED_NEGATIVE period (cancelled) → ❌ <b>Месячные</b> {DD месяц}
                                          «{short}»

`{date}` is the bare `DD месяц` form via `format_day_month` (no relative
phrasing — that's list-view only). The optional `«short»` line carries
the LLM-emitted `short_*` from the closing event, HTML-escaped here.
The expandable `<blockquote>{full_*}</blockquote>` is appended by the
main-card body builder via `format_full_text_block` — NOT this module.

Date for coke active/closed:
* COKE_ACTIVE  → cycle's calendar end day (start + 20).
* CLOSED_SUCCESS → `closed_at`.
* CLOSED_NEGATIVE coke → `closed_at`.
* WAITING_PERIOD → `expected` (whether or not overdue — same icon).
* CLOSED_NEGATIVE period → `closed_at`.
"""

from __future__ import annotations

import html as _html
from datetime import date, timedelta

from libs.i18n import _lang_var
from potential.features.potential_pipeline.render.weekday import format_day_month
from potential.features.potential_pipeline.templates.period_templates import (
    PeriodMainLineTemplates,
)
from potential.models.enums import ReasonCode, TrackStateKind
from potential.models.track_state import PeriodTrackState


def _short(state: PeriodTrackState) -> str:
    """Pick localized short and HTML-escape — line builder's responsibility."""
    raw = (
        state.closed_reason_uz
        if _lang_var.get() == "uz"
        else state.closed_reason_ru
    )
    return _html.escape(raw or "")


def build_track_a_line(state: PeriodTrackState) -> str:
    """Y-format Track A track-line — see module docstring for the catalog."""
    if state.kind == TrackStateKind.EMPTY:
        return ""

    if state.kind == TrackStateKind.WAITING_PERIOD and state.expected is not None:
        return PeriodMainLineTemplates.waiting_active(
            day_month=format_day_month(state.expected),
        )

    if state.kind == TrackStateKind.COKE_ACTIVE and state.coke_start is not None:
        end_day: date = state.coke_start + timedelta(days=20)
        return PeriodMainLineTemplates.coke_active(day_month=format_day_month(end_day))

    if (
        state.kind == TrackStateKind.CLOSED_SUCCESS
        and state.closed_at is not None
    ):
        return PeriodMainLineTemplates.coke_closed_success(
            day_month=format_day_month(state.closed_at),
        )

    if state.kind == TrackStateKind.CLOSED_NEGATIVE and state.closed_at is not None:
        if state.closed_reason_code == ReasonCode.STOPPED_COKE.value:
            return PeriodMainLineTemplates.coke_closed_negative(
                day_month=format_day_month(state.closed_at),
                short=_short(state),
            )
        if state.closed_reason_code == ReasonCode.PERIOD_CANCELLED.value:
            return PeriodMainLineTemplates.period_closed_negative(
                day_month=format_day_month(state.closed_at),
                short=_short(state),
            )

    # Defensive default: render nothing instead of crashing.
    return ""
