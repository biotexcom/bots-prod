"""S40 Bug 17 — overdue ⚠️ warning on doctor_1st track line."""

from __future__ import annotations

from datetime import date

from potential.features.potential_pipeline.render.track_b_doctor_1st_line import (
    build_doctor_1st_lines,
)
from potential.models.doctor_1st_state import Doctor1stState
from potential.models.enums import TrackBStageKind
from potential.models.treatment_state import TreatmentState


class TestBug17OverdueWarning:
    def test_active_overdue_has_warning_triangle(self) -> None:
        state = Doctor1stState(
            kind=TrackBStageKind.ACTIVE,
            scheduled_date=date(2026, 5, 10),
        )
        treatment = TreatmentState()
        lines = build_doctor_1st_lines(state, treatment, today=date(2026, 5, 15))
        assert len(lines) == 1
        assert "⚠️" in lines[0].text

    def test_active_future_no_warning(self) -> None:
        state = Doctor1stState(
            kind=TrackBStageKind.ACTIVE,
            scheduled_date=date(2026, 5, 20),
        )
        treatment = TreatmentState()
        lines = build_doctor_1st_lines(state, treatment, today=date(2026, 5, 15))
        assert len(lines) == 1
        assert "⚠️" not in lines[0].text

    def test_active_today_no_warning(self) -> None:
        state = Doctor1stState(
            kind=TrackBStageKind.ACTIVE,
            scheduled_date=date(2026, 5, 15),
        )
        treatment = TreatmentState()
        lines = build_doctor_1st_lines(state, treatment, today=date(2026, 5, 15))
        assert len(lines) == 1
        assert "⚠️" not in lines[0].text
