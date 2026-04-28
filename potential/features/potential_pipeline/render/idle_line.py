"""Phase S11 — IDLE list line: '💤 [last-track-icon] N дней назад'."""

from __future__ import annotations

from datetime import date

from libs.i18n import _t
from potential.features.potential_pipeline.render.relative_date import days_word
from potential.models.enums import TrackStateKind
from potential.models.list_page import CandidateRow


def _last_close_icon(row: CandidateRow) -> str:
    """Pick the icon of the most-recently-closed track for the idle line."""
    candidates: list[tuple[date, str]] = []
    if row.track_a.kind in {TrackStateKind.CLOSED_SUCCESS, TrackStateKind.CLOSED_NEGATIVE}:
        if row.track_a.closed_at is not None:
            # Differentiate coke vs period via reason code if present.
            if row.track_a.coke_total_days > 0:
                candidates.append((row.track_a.closed_at, "💊"))
            else:
                candidates.append((row.track_a.closed_at, "🌙"))
    if row.track_b.kind in {TrackStateKind.CLOSED_SUCCESS, TrackStateKind.CLOSED_NEGATIVE}:
        if row.track_b.closed_at is not None:
            icon = "🤒" if row.track_b.treatment_end_date is not None else "🧪"
            candidates.append((row.track_b.closed_at, icon))
    if row.track_c.kind in {TrackStateKind.CLOSED_SUCCESS, TrackStateKind.CLOSED_NEGATIVE}:
        if row.track_c.closed_at is not None:
            candidates.append((row.track_c.closed_at, "💭"))
    if not candidates:
        return "💤"
    candidates.sort(reverse=True)
    return candidates[0][1]


def build_idle_line(row: CandidateRow, today: date) -> str:
    icon = _last_close_icon(row)
    # "Days idle" approximated by gap between today and the most-recent close.
    last_close: date | None = None
    for state in (row.track_a, row.track_b, row.track_c):
        if state.kind in {TrackStateKind.CLOSED_SUCCESS, TrackStateKind.CLOSED_NEGATIVE} and state.closed_at is not None:
            if last_close is None or state.closed_at > last_close:
                last_close = state.closed_at
    if last_close is None:
        return _t(ru="💤 Простаивает", uz="💤 Bo'sh turibdi")
    n = max(1, (today - last_close).days)
    return _t(
        ru=f"💤 {icon} {n} {days_word(n)} назад",
        uz=f"💤 {icon} {n} {days_word(n)} oldin",
    )
