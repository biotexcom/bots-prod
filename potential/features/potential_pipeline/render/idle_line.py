"""Phase S11 — IDLE list line: '💤 [last-track-icon] N дней назад'."""

from __future__ import annotations

from datetime import date
from typing import Final

from libs.i18n import _t
from potential.features.potential_pipeline.render.relative_date import days_word
from potential.models.enums import TrackStateKind
from potential.models.list_page import CandidateRow

_CLOSED: Final[frozenset[TrackStateKind]] = frozenset(
    {TrackStateKind.CLOSED_SUCCESS, TrackStateKind.CLOSED_NEGATIVE}
)


def _last_close_icon(row: CandidateRow) -> str:
    """Pick the icon of the most-recently-closed track for the idle line."""
    candidates: list[tuple[date, str]] = []
    if row.track_a.kind in _CLOSED and row.track_a.closed_at is not None:
        # Differentiate coke vs period via reason code if present.
        icon_a = "💊" if row.track_a.coke_total_days > 0 else "🌙"
        candidates.append((row.track_a.closed_at, icon_a))
    if row.track_b.kind in _CLOSED and row.track_b.closed_at is not None:
        icon_b = "🤒" if row.track_b.treatment_end_date is not None else "🧪"
        candidates.append((row.track_b.closed_at, icon_b))
    if row.track_c.kind in _CLOSED and row.track_c.closed_at is not None:
        candidates.append((row.track_c.closed_at, "💭"))
    dif = row.track_d
    if dif.dif_phase in ("injected", "skipped") and dif.dif_date is not None:
        candidates.append((dif.dif_date, "💉"))
    if row.track_d.flight_phase == "not_flown" and row.track_d.flight_date is not None:
        candidates.append((row.track_d.flight_date, "✈️"))
    if not candidates:
        return "💤"
    candidates.sort(reverse=True)
    return candidates[0][1]


def build_idle_line(row: CandidateRow, today: date) -> str:
    icon = _last_close_icon(row)
    # "Days idle" approximated by gap between today and the most-recent close.
    last_close: date | None = None
    for state in (row.track_a, row.track_b, row.track_c):
        if (
            state.kind in _CLOSED
            and state.closed_at is not None
            and (last_close is None or state.closed_at > last_close)
        ):
            last_close = state.closed_at
    td = row.track_d
    if (
        td.dif_date is not None
        and td.dif_phase in ("injected", "skipped")
        and (last_close is None or td.dif_date > last_close)
    ):
        last_close = td.dif_date
    if (
        td.flight_date is not None
        and td.flight_phase == "not_flown"
        and (last_close is None or td.flight_date > last_close)
    ):
        last_close = td.flight_date
    if last_close is None:
        return _t(ru="💤 Простаивает", uz="💤 Bo'sh turibdi")
    n = max(1, (today - last_close).days)
    return _t(
        ru=f"💤 {icon} {n} {days_word(n)} назад",
        uz=f"💤 {icon} {n} {days_word(n)} oldin",
    )
