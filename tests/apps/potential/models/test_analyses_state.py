"""tests/potential/models/test_analyses_state.py"""

from __future__ import annotations

from datetime import date

from apps.potential.models.analyses_state import AnalysesState
from apps.potential.models.enums import TrackBStageKind


def test_default_empty() -> None:
    s = AnalysesState()
    assert s.kind == TrackBStageKind.EMPTY
    assert s.appointment_date is None
    assert s.extension_count == 0
    assert s.is_retake is False
    assert s.submitted_at is None
    assert s.closed_at is None
    assert s.full_ru == ""
    assert s.full_uz == ""


def test_frozen() -> None:
    s = AnalysesState()
    try:
        s.kind = TrackBStageKind.ACTIVE  # type: ignore[misc]
        raise AssertionError("should be frozen")
    except AttributeError:
        pass


def test_active_with_fields() -> None:
    s = AnalysesState(
        kind=TrackBStageKind.ACTIVE,
        appointment_date=date(2026, 5, 25),
        extension_count=1,
        full_ru="Заболела",
        full_uz="Kasal bo'ldi",
    )
    assert s.kind == TrackBStageKind.ACTIVE
    assert s.appointment_date == date(2026, 5, 25)
    assert s.extension_count == 1
    assert s.full_ru == "Заболела"
