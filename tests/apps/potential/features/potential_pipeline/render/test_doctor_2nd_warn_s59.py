"""S59 Bugfix 3: 🥼🥼 Doctor 2nd must show ⚠️ on overdue (warn=True)."""

from __future__ import annotations

from datetime import date

from apps.potential.features.potential_pipeline.render.track_b_doctor_2nd_line import (
    build_doctor_2nd_lines,
)
from apps.potential.models.doctor_2nd_state import Doctor2ndState
from apps.potential.models.enums import TrackBStageKind


def test_doctor_2nd_separate_fold_shows_warn_when_overdue() -> None:
    """build_doctor_2nd_lines: overdue scheduled_date → ⚠️ in output."""
    state = Doctor2ndState(
        kind=TrackBStageKind.ACTIVE,
        scheduled_date=date(2026, 5, 10),
    )
    lines = build_doctor_2nd_lines(state, today=date(2026, 5, 15))
    assert len(lines) == 1
    assert "⚠️" in lines[0].text


def test_doctor_2nd_not_overdue_no_warn() -> None:
    """Sanity: future scheduled_date → no ⚠️."""
    state = Doctor2ndState(
        kind=TrackBStageKind.ACTIVE,
        scheduled_date=date(2026, 5, 20),
    )
    lines = build_doctor_2nd_lines(state, today=date(2026, 5, 15))
    assert len(lines) == 1
    assert "⚠️" not in lines[0].text


def test_doctor_2nd_active_line_quotes_reason_only_after_reschedule() -> None:
    """ACTIVE line carries full_* ONLY after a reschedule (analyses pattern)."""
    today = date(2026, 6, 11)
    plain = Doctor2ndState(
        kind=TrackBStageKind.ACTIVE, scheduled_date=date(2026, 6, 20)
    )
    extended = Doctor2ndState(
        kind=TrackBStageKind.ACTIVE,
        scheduled_date=date(2026, 6, 20),
        extension_count=1,
        full_ru="Заболела",
        full_uz="Kasal bo'ldi",
    )
    assert build_doctor_2nd_lines(plain, today=today)[0].full_ru == ""
    line = build_doctor_2nd_lines(extended, today=today)[0]
    assert line.full_ru == "Заболела" and line.full_uz == "Kasal bo'ldi"
