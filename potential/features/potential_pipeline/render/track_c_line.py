from __future__ import annotations

from datetime import date

from libs.common.timezone import business_today
from potential.features.potential_pipeline.render.action_icon import ActionIcon
from potential.features.potential_pipeline.render.track_line import (
    TrackLine,
    status_circle,
)
from potential.features.potential_pipeline.render.weekday import (
    format_date_with_relative,
    format_day_month_short,
)
from potential.models.enums import TrackStateKind
from potential.models.track_state import OtherTrackState


def build_track_c_lines(
    state: OtherTrackState, today: date | None = None
) -> list[TrackLine]:
    if today is None:
        today = business_today()
    if state.kind == TrackStateKind.EMPTY:
        return []

    icon = ActionIcon.OTHER.value

    if state.kind == TrackStateKind.OTHER_ACTIVE and state.end_date is not None:
        circle = status_circle(state.end_date, today)
        body = format_date_with_relative(icon, state.end_date, today)
        return [
            TrackLine(
                sort_date=state.end_date,
                text=f"{circle} {body}",
                full_ru=state.full_ru,
                full_uz=state.full_uz,
            )
        ]

    if state.kind == TrackStateKind.CLOSED_SUCCESS and state.closed_at is not None:
        date_str = format_day_month_short(state.closed_at, today=today)
        return [
            TrackLine(
                sort_date=state.closed_at,
                text=f"🟢 {icon} {date_str}",
                full_ru=state.full_ru,
                full_uz=state.full_uz,
            )
        ]

    if state.kind == TrackStateKind.CLOSED_NEGATIVE and state.closed_at is not None:
        date_str = format_day_month_short(state.closed_at, today=today)
        return [
            TrackLine(
                sort_date=state.closed_at,
                text=f"❌ {icon} {date_str}",
                full_ru=state.full_ru,
                full_uz=state.full_uz,
            )
        ]

    return []


def build_track_c_line(state: OtherTrackState) -> str:
    lines = build_track_c_lines(state)
    return "\n".join(tl.text for tl in lines)
