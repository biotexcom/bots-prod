"""Phase S42 Bug 5 part 3: expandable on doctor_1st_waiting analyses_done line."""

from __future__ import annotations

from datetime import date

from potential.features.potential_pipeline.render.track_b_line import (
    build_track_b_lines,
)
from potential.models.enums import TrackStateKind
from potential.models.track_state import AnalysisTrackState


def test_doctor_1st_waiting_shows_expandable_on_analyses_done_line() -> None:
    state = AnalysisTrackState(
        kind=TrackStateKind.ANALYSIS_ACTIVE,
        substage="doctor_1st_waiting",
        appointment_date=date(2026, 5, 14),
        submitted_at=date(2026, 5, 14),
        full_ru="Перенос: болезнь",
        full_uz="Ko'chirish: kasallik",
    )
    lines = build_track_b_lines(state, today=date(2026, 5, 20))
    assert len(lines) == 2
    analyses_done_line = lines[0]
    assert analyses_done_line.full_ru == "Перенос: болезнь"
    assert analyses_done_line.full_uz == "Ko'chirish: kasallik"
