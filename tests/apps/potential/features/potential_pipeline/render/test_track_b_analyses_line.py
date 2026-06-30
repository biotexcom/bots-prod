"""S40 Bug 6 — yellow circle on analyses track line."""

from __future__ import annotations

from datetime import date

from apps.potential.features.potential_pipeline.render.track_b_analyses_line import (
    build_analyses_lines,
)
from apps.potential.models.analyses_state import AnalysesState
from apps.potential.models.enums import TrackBStageKind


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

    def test_closed_success_renders_accordion(self) -> None:
        """S44: CLOSED_SUCCESS with full_ru/full_uz renders accordion."""
        state = AnalysesState(
            kind=TrackBStageKind.CLOSED_SUCCESS,
            appointment_date=date(2026, 5, 28),
            closed_at=date(2026, 5, 28),
            full_ru="Не нашла машину — приедет позже",
            full_uz="Mashina topmadi — keyin keladi",
        )
        lines = build_analyses_lines(state, today=date(2026, 5, 29))
        assert len(lines) == 1
        assert lines[0].full_ru == "Не нашла машину — приедет позже"
        assert lines[0].full_uz == "Mashina topmadi — keyin keladi"

    def test_empty_returns_no_lines(self) -> None:
        state = AnalysesState(kind=TrackBStageKind.EMPTY)
        lines = build_analyses_lines(state, today=date(2026, 5, 20))
        assert lines == []
