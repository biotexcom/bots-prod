"""S40 Bug 6 — yellow circle on analyses track line."""

from __future__ import annotations

from datetime import date

from potential.features.potential_pipeline.render.track_b_analyses_line import (
    build_analyses_lines,
)
from potential.models.analyses_state import AnalysesState
from potential.models.enums import TrackBStageKind


class TestBug6YellowCircle:
    def test_active_future_date_has_yellow_circle(self) -> None:
        state = AnalysesState(
            kind=TrackBStageKind.ACTIVE,
            appointment_date=date(2026, 6, 1),
        )
        lines = build_analyses_lines(state, today=date(2026, 5, 20))
        assert len(lines) == 1
        assert "🟡" in lines[0].text

    def test_active_past_date_has_orange_circle(self) -> None:
        state = AnalysesState(
            kind=TrackBStageKind.ACTIVE,
            appointment_date=date(2026, 5, 10),
        )
        lines = build_analyses_lines(state, today=date(2026, 5, 20))
        assert len(lines) == 1
        assert "🟠" in lines[0].text

    def test_empty_returns_no_lines(self) -> None:
        state = AnalysesState(kind=TrackBStageKind.EMPTY)
        lines = build_analyses_lines(state, today=date(2026, 5, 20))
        assert lines == []
