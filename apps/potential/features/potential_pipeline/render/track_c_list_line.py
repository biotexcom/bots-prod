"""Track C list-mode line with relative suffix."""

from __future__ import annotations

from datetime import date

from apps.potential.features.potential_pipeline.render.action_icon import ActionIcon
from apps.potential.features.potential_pipeline.render.track_line import TrackLine
from apps.potential.features.potential_pipeline.render.weekday import (
    format_date_with_relative,
)
from apps.potential.models.enums import TrackStateKind
from apps.potential.models.track_state import OtherTrackState


def build_track_c_list_line(state: OtherTrackState, today: date) -> TrackLine | None:
    if state.kind != TrackStateKind.OTHER_ACTIVE:
        return None
    if state.end_date is None:
        return TrackLine(
            sort_date=today,
            text=ActionIcon.OTHER.value,
            full_ru=state.full_ru,
            full_uz=state.full_uz,
        )
    text = format_date_with_relative(ActionIcon.OTHER.value, state.end_date, today)
    return TrackLine(
        sort_date=state.end_date,
        text=text,
        full_ru=state.full_ru,
        full_uz=state.full_uz,
    )
