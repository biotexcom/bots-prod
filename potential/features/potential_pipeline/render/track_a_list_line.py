"""Track A list-mode line with relative suffix + coke N/21."""

from __future__ import annotations

from datetime import date, timedelta

from potential.features.potential_pipeline.render.weekday import (
    format_date_with_relative,
    format_day_month_short,
    format_relative_suffix,
)
from potential.models.period_enums import CokeKind, PeriodKind
from potential.models.track_state import CokeState, PeriodState

_COKE_TOTAL: int = 21


def build_track_a_list_line(period: PeriodState, coke: CokeState, today: date) -> str:
    if period.kind == PeriodKind.WAITING and period.expected is not None:
        return format_date_with_relative("🌙", period.expected, today)
    if coke.kind == CokeKind.ACTIVE and coke.coke_start is not None:
        end_day = coke.coke_start + timedelta(days=20)
        date_str = format_day_month_short(end_day, today=today)
        display_day = min(coke.coke_day, _COKE_TOTAL)
        counter = f"{display_day}/{_COKE_TOTAL}"
        if coke.coke_day > _COKE_TOTAL:
            overdue = coke.coke_day - _COKE_TOTAL
            overdue_suffix = format_relative_suffix(-overdue)
            return f"💊 {date_str} {counter} {overdue_suffix}"
        return f"💊 {date_str} {counter}"
    return ""
