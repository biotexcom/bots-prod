"""Phase S14 §7.7 Rule 9 — Track C track-line for main card.

Y-format dispatcher:

    EMPTY                              → ""               (rendered nothing)
    OTHER_ACTIVE                       → 🔖 <b>Другое</b> {DD месяц}
                                          «{short}»
    CLOSED_SUCCESS (done)              → ✅ <b>Другое</b> {DD месяц}
    CLOSED_NEGATIVE (cancelled)        → ❌ <b>Другое</b> {DD месяц}
                                          «{short}»

`{date}` is the bare `DD месяц` form via `format_day_month` (no relative
phrasing — that's list-view only). The optional `«short»` line carries the
LLM-emitted text from the active or cancellation event, HTML-escaped here.
The expandable `<blockquote>{full_*}</blockquote>` is appended by the
main-card body builder via `format_full_text_block` — NOT this module.

Date selection per state:
* OTHER_ACTIVE     → `end_date`
* CLOSED_SUCCESS   → `closed_at`
* CLOSED_NEGATIVE  → `closed_at`

«short» source per state (matches `compute_track_c`):
* OTHER_ACTIVE     → `description_*` (populated from event payload `short_*`)
* CLOSED_NEGATIVE  → `closed_reason_*` (populated from cancel event `short_*`)
"""

from __future__ import annotations

import html as _html

from libs.i18n import _lang_var
from potential.features.potential_pipeline.render.weekday import format_day_month
from potential.features.potential_pipeline.templates.track_c import (
    TrackCMainLineTemplates,
)
from potential.models.enums import TrackStateKind
from potential.models.track_state import OtherTrackState


def _short(state: OtherTrackState) -> str:
    """Pick localized short and HTML-escape — line builder's responsibility.

    OTHER_ACTIVE reads `description_*` (the active "what is it" text);
    CLOSED_NEGATIVE reads `closed_reason_*` (the cancellation reason).
    Other kinds have no «short».
    """
    is_uz = _lang_var.get() == "uz"
    if state.kind == TrackStateKind.OTHER_ACTIVE:
        raw = state.description_uz if is_uz else state.description_ru
    elif state.kind == TrackStateKind.CLOSED_NEGATIVE:
        raw = state.closed_reason_uz if is_uz else state.closed_reason_ru
    else:
        raw = ""
    return _html.escape(raw or "")


def build_track_c_line(state: OtherTrackState) -> str:
    """Y-format Track C track-line — see module docstring for the catalog."""
    if state.kind == TrackStateKind.EMPTY:
        return ""

    if state.kind == TrackStateKind.OTHER_ACTIVE and state.end_date is not None:
        return TrackCMainLineTemplates.track_c_active(
            day_month=format_day_month(state.end_date),
            short=_short(state),
        )

    if state.kind == TrackStateKind.CLOSED_SUCCESS and state.closed_at is not None:
        return TrackCMainLineTemplates.track_c_closed_success(
            day_month=format_day_month(state.closed_at),
        )

    if state.kind == TrackStateKind.CLOSED_NEGATIVE and state.closed_at is not None:
        return TrackCMainLineTemplates.track_c_closed_negative(
            day_month=format_day_month(state.closed_at),
            short=_short(state),
        )

    # Defensive default: render nothing instead of crashing.
    return ""
