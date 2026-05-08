"""Phase S18a — idle list line: '💤 {status} {domain_icon} {date}' per design §8.1."""

from __future__ import annotations

from datetime import date
from typing import Final

from libs.i18n import _t
from potential.features.potential_pipeline.render.weekday import format_day_month_short
from potential.models.enums import TrackStateKind
from potential.models.list_page import CandidateRow

_CLOSED: Final[frozenset[TrackStateKind]] = frozenset(
    {TrackStateKind.CLOSED_SUCCESS, TrackStateKind.CLOSED_NEGATIVE}
)

_POSITIVE: Final[frozenset[TrackStateKind]] = frozenset({TrackStateKind.CLOSED_SUCCESS})


def build_idle_line(row: CandidateRow, today: date) -> str:
    candidates: list[tuple[date, TrackStateKind, str]] = []
    if row.track_a.kind in _CLOSED and row.track_a.closed_at is not None:
        icon_a = "💊" if row.track_a.coke_total_days > 0 else "🌙"
        candidates.append((row.track_a.closed_at, row.track_a.kind, icon_a))
    if row.track_b.kind in _CLOSED and row.track_b.closed_at is not None:
        icon_b = "🤒" if row.track_b.treatment_end_date is not None else "🧪"
        candidates.append((row.track_b.closed_at, row.track_b.kind, icon_b))
    if row.track_c.kind in _CLOSED and row.track_c.closed_at is not None:
        candidates.append((row.track_c.closed_at, row.track_c.kind, "🔖"))
    td = row.track_d
    if td.dif_phase in ("injected", "skipped") and td.dif_date is not None:
        dif_kind = (
            TrackStateKind.CLOSED_SUCCESS
            if td.dif_phase == "injected"
            else TrackStateKind.CLOSED_NEGATIVE
        )
        candidates.append((td.dif_date, dif_kind, "💉"))
    if td.flight_phase == "not_flown" and td.flight_date is not None:
        candidates.append((td.flight_date, TrackStateKind.CLOSED_NEGATIVE, "✈️"))
    if not candidates:
        return _t(ru="💤", uz="💤")
    candidates.sort(key=lambda c: c[0], reverse=True)
    close_date, kind, domain_icon = candidates[0]
    status_icon = "✅" if kind in _POSITIVE else "❌"
    day_month = format_day_month_short(close_date, today=today)
    return f"💤 {status_icon} {domain_icon} {day_month}"
