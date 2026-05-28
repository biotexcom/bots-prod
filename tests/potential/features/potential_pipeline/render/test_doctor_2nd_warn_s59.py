"""S59 Bugfix 3: 🥼🥼 Doctor 2nd must show ⚠️ on overdue (warn=True)."""

from __future__ import annotations

from datetime import date

from potential.features.potential_pipeline.render.track_b_doctor_2nd_line import (
    build_doctor_2nd_lines,
)
from potential.features.potential_pipeline.render.track_b_line import (
    build_track_b_lines,
)
from potential.models.doctor_2nd_state import Doctor2ndState
from potential.models.enums import TrackBStageKind, TrackStateKind
from potential.models.track_state import AnalysisTrackState


def test_doctor_2nd_separate_fold_shows_warn_when_overdue() -> None:
    """build_doctor_2nd_lines: overdue scheduled_date → ⚠️ in output."""
    state = Doctor2ndState(
        kind=TrackBStageKind.ACTIVE,
        scheduled_date=date(2026, 5, 10),
    )
    lines = build_doctor_2nd_lines(state, today=date(2026, 5, 15))
    assert len(lines) == 1
    assert "⚠️" in lines[0].text


def test_doctor_2nd_combined_fold_shows_warn_when_overdue() -> None:
    """build_track_b_lines: combined fold with donor_verdict_at overdue → ⚠️."""
    state = AnalysisTrackState(
        kind=TrackStateKind.WAITING_DONOR_VERDICT,
        substage="donor_2nd_waiting",
        appointment_date=date(2026, 4, 20),
        submitted_at=date(2026, 4, 20),
        doctor_1st_kind=TrackBStageKind.CLOSED_SUCCESS,
        doctor_2nd_kind=TrackBStageKind.ACTIVE,
        donor_verdict_at=date(2026, 5, 10),
    )
    lines = build_track_b_lines(state, today=date(2026, 5, 15))
    doctor_2nd_lines = [ln for ln in lines if "🥼🥼" in ln.text]
    assert len(doctor_2nd_lines) >= 1
    assert any("⚠️" in ln.text for ln in doctor_2nd_lines)


def test_doctor_2nd_not_overdue_no_warn() -> None:
    """Sanity: future scheduled_date → no ⚠️."""
    state = Doctor2ndState(
        kind=TrackBStageKind.ACTIVE,
        scheduled_date=date(2026, 5, 20),
    )
    lines = build_doctor_2nd_lines(state, today=date(2026, 5, 15))
    assert len(lines) == 1
    assert "⚠️" not in lines[0].text
