"""build_list_text never renders a non-NEW row as name-only — 💤 idle fallback."""

from __future__ import annotations

from datetime import UTC, date, datetime

from apps.potential.features.potential_pipeline.render.list_view import build_list_text
from apps.potential.models.enums import CardMode, PriorityGroup
from apps.potential.models.list_page import CandidateRow, ListPageData
from apps.potential.models.track_state import (
    CokeState,
    DifTrackState,
    OtherTrackState,
    PeriodState,
)


def test_non_new_row_with_no_active_view_falls_back_to_idle_not_name_only() -> None:
    # Pathological: priority_group not NEW/IDLE but no visible active track.
    row = CandidateRow(
        id=1,
        name="Гуля",
        pipeline_added_at=datetime(2026, 5, 1, tzinfo=UTC),
        period=PeriodState(),
        coke=CokeState(),
        track_c=OtherTrackState(),
        track_d=DifTrackState(),
        final=None,
        card_mode=CardMode.NORMAL,
        priority_group=PriorityGroup.DOCTOR_2ND,
        sort_key=(0, 0, 0.0, 0),
    )
    data = ListPageData(
        rows=(row,), page=1, total_pages=1, total=1, filter=None, counts={}
    )
    text = build_list_text(data, today=date(2026, 6, 5))
    assert "Гуля" in text
    assert "💤" in text  # idle fallback, NOT just the name
