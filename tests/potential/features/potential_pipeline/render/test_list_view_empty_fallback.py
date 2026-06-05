"""build_list_text never renders a non-NEW row as name-only — 💤 idle fallback."""

from __future__ import annotations

from datetime import date, datetime, timezone

from potential.features.potential_pipeline.render.list_view import build_list_text
from potential.models.enums import CardMode, PriorityGroup
from potential.models.list_page import CandidateRow, ListPageData
from potential.models.track_state import (
    AnalysisTrackState,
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
        pipeline_added_at=datetime(2026, 5, 1, tzinfo=timezone.utc),
        period=PeriodState(),
        coke=CokeState(),
        track_b=AnalysisTrackState(),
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
