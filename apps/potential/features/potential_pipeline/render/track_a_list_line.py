"""Track A list-mode line with relative suffix + coke counter."""

from __future__ import annotations

from datetime import date, timedelta

from apps.potential.common.constants import COKE_COURSE_DAYS
from apps.potential.features.potential_pipeline.render.action_icon import ActionIcon
from apps.potential.features.potential_pipeline.render.track_line import TrackLine
from apps.potential.features.potential_pipeline.render.weekday import (
    format_date_with_relative,
    format_day_month_short,
    format_relative_suffix,
)
from apps.potential.models.period_enums import CokeKind, PeriodKind
from apps.potential.models.track_state import CokeState, PeriodState


def build_track_a_list_line(
    period: PeriodState, coke: CokeState, today: date
) -> TrackLine | None:
    if coke.kind == CokeKind.ACTIVE and coke.coke_start is not None:
        total = COKE_COURSE_DAYS * (1 + coke.extension_count)
        end_day = coke.coke_start + timedelta(days=total - 1)
        date_str = format_day_month_short(end_day, today=today)
        display_day = min(coke.coke_day, total)
        counter = f"{display_day}/{total}"
        if coke.coke_day > total:
            overdue = coke.coke_day - total
            overdue_suffix = format_relative_suffix(-overdue)
            text = f"{ActionIcon.COKE.value} {date_str} {counter} {overdue_suffix}"
        else:
            text = f"{ActionIcon.COKE.value} {date_str} {counter}"
        return TrackLine(
            sort_date=end_day, text=text, full_ru=coke.full_ru, full_uz=coke.full_uz
        )
    if period.kind == PeriodKind.WAITING and period.expected is not None:
        text = format_date_with_relative(
            ActionIcon.PERIOD.value, period.expected, today
        )
        return TrackLine(
            sort_date=period.expected,
            text=text,
            full_ru=period.full_ru,
            full_uz=period.full_uz,
        )
    return None
