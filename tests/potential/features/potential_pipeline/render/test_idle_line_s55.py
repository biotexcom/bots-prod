"""S55 bugfix 1 — idle line shows coke counter even when coke_total_days=0."""

from __future__ import annotations

from datetime import date, datetime

from potential.features.potential_pipeline.render.idle_line import build_idle_line
from potential.models.enums import CardMode, PriorityGroup, TrackStateKind
from potential.models.list_page import CandidateRow
from potential.models.period_enums import CokeKind
from potential.models.track_state import (
    AnalysisTrackState,
    CokeState,
    OtherTrackState,
    PeriodState,
)


class TestIdleLineCokeTotalDaysZero:
    def test_coke_counter_shown_when_zero(self) -> None:
        """💊 idle line must show 0/21 counter even when coke_total_days=0."""
        row = CandidateRow(
            id=1,
            name="Test",
            pipeline_added_at=datetime(2026, 5, 1),
            period=PeriodState(),
            coke=CokeState(
                kind=CokeKind.STOPPED,
                coke_start=date(2026, 6, 5),
                closed_at=date(2026, 5, 27),
                coke_total_days=0,
                extension_count=0,
            ),
            track_b=AnalysisTrackState(kind=TrackStateKind.EMPTY),
            track_c=OtherTrackState(kind=TrackStateKind.EMPTY),
            final=None,
            card_mode=CardMode.NORMAL,
            priority_group=PriorityGroup.IDLE,
            sort_key=(5, 0, 0.0, 1),
        )
        line, _ = build_idle_line(row, today=date(2026, 5, 28))
        assert "0/21" in line

    def test_coke_counter_with_extension(self) -> None:
        """💊 idle line must show N/42 when extension_count=1."""
        row = CandidateRow(
            id=1,
            name="Test",
            pipeline_added_at=datetime(2026, 5, 1),
            period=PeriodState(),
            coke=CokeState(
                kind=CokeKind.STOPPED,
                coke_start=date(2026, 5, 1),
                closed_at=date(2026, 5, 20),
                coke_total_days=15,
                extension_count=1,
            ),
            track_b=AnalysisTrackState(kind=TrackStateKind.EMPTY),
            track_c=OtherTrackState(kind=TrackStateKind.EMPTY),
            final=None,
            card_mode=CardMode.NORMAL,
            priority_group=PriorityGroup.IDLE,
            sort_key=(5, 0, 0.0, 1),
        )
        line, _ = build_idle_line(row, today=date(2026, 5, 28))
        assert "15/42" in line
