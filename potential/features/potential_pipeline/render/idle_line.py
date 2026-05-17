"""Idle list line: '💤 {status} {domain_icon} {date}' + «short»."""

from __future__ import annotations

from datetime import date
from typing import Final

from libs.i18n import _lang_var, _t
from potential.features.potential_pipeline.render.track_a_line import _COKE_TOTAL
from potential.features.potential_pipeline.render.weekday import format_day_month_short
from potential.models.enums import TrackStateKind
from potential.models.list_page import CandidateRow
from potential.models.period_enums import CokeKind, PeriodKind

_CLOSED: Final[frozenset[TrackStateKind]] = frozenset(
    {TrackStateKind.CLOSED_SUCCESS, TrackStateKind.CLOSED_NEGATIVE}
)

_POSITIVE: Final[frozenset[TrackStateKind]] = frozenset({TrackStateKind.CLOSED_SUCCESS})


def build_idle_line(row: CandidateRow, today: date) -> tuple[str, str]:
    candidates: list[tuple[date, TrackStateKind, str, str, str]] = []
    ck = row.coke
    pk = row.period
    ta_closed = (
        ck.kind in (CokeKind.FINISHED, CokeKind.STOPPED)
        or pk.kind == PeriodKind.CANCELLED
    )
    closed_at = ck.closed_at or pk.closed_at
    if ta_closed and closed_at is not None:
        icon_a = "💊" if ck.coke_total_days > 0 else "🌙"
        ta_positive = ck.kind == CokeKind.FINISHED
        ta_track_kind = (
            TrackStateKind.CLOSED_SUCCESS
            if ta_positive
            else TrackStateKind.CLOSED_NEGATIVE
        )
        reason_src = ck if ck.closed_reason_code else pk
        candidates.append(
            (
                closed_at,
                ta_track_kind,
                icon_a,
                reason_src.closed_reason_ru,
                reason_src.closed_reason_uz,
            )
        )
    if row.track_b.kind in _CLOSED and row.track_b.closed_at is not None:
        icon_b = "🤒" if row.track_b.treatment_end_date is not None else "🧪"
        candidates.append(
            (
                row.track_b.closed_at,
                row.track_b.kind,
                icon_b,
                row.track_b.short_ru,
                row.track_b.short_uz,
            )
        )
    if row.track_c.kind in _CLOSED and row.track_c.closed_at is not None:
        candidates.append(
            (
                row.track_c.closed_at,
                row.track_c.kind,
                "🔖",
                row.track_c.description_ru,
                row.track_c.description_uz,
            )
        )
    td = row.track_d
    if td.dif_phase in ("injected", "skipped") and td.dif_date is not None:
        dif_kind = (
            TrackStateKind.CLOSED_SUCCESS
            if td.dif_phase == "injected"
            else TrackStateKind.CLOSED_NEGATIVE
        )
        candidates.append(
            (
                td.dif_date,
                dif_kind,
                "💉",
                td.dif_short_ru,
                td.dif_short_uz,
            )
        )
    if td.flight_phase == "not_flown" and td.flight_date is not None:
        candidates.append(
            (
                td.flight_date,
                TrackStateKind.CLOSED_NEGATIVE,
                "✈️",
                td.flight_short_ru,
                td.flight_short_uz,
            )
        )
    if not candidates:
        return _t(ru="💤", uz="💤"), ""
    candidates.sort(key=lambda c: c[0], reverse=True)
    close_date, kind, domain_icon, short_ru, short_uz = candidates[0]
    status_icon = "✅" if kind in _POSITIVE else "❌"
    day_month = format_day_month_short(close_date, today=today)
    line = f"💤 {status_icon} {domain_icon} {day_month}"
    if domain_icon == "💊" and row.coke.coke_total_days > 0:
        _coke_total = _COKE_TOTAL * (1 + row.coke.extension_count)
        line = f"{line} {row.coke.coke_total_days}/{_coke_total}"
    short_text = ""
    if kind not in _POSITIVE:
        import html as _html

        raw = short_uz if _lang_var.get() == "uz" else short_ru
        if raw:
            short_text = f"<b>«{_html.escape(raw)}»</b>"
    return line, short_text
