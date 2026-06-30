"""tests/potential/models/test_doctor_1st_state.py"""

from __future__ import annotations

from datetime import date

from apps.potential.models.doctor_1st_state import Doctor1stState
from apps.potential.models.enums import TrackBStageKind


def test_default_empty() -> None:
    s = Doctor1stState()
    assert s.kind == TrackBStageKind.EMPTY
    assert s.scheduled_date is None
    assert s.closed_at is None
    assert s.verdict is None
    assert s.full_ru == ""


def test_frozen() -> None:
    s = Doctor1stState()
    try:
        s.kind = TrackBStageKind.ACTIVE  # type: ignore[misc]
        raise AssertionError("should be frozen")
    except AttributeError:
        pass


def test_active_with_scheduled_date() -> None:
    s = Doctor1stState(
        kind=TrackBStageKind.ACTIVE,
        scheduled_date=date(2026, 6, 10),
    )
    assert s.scheduled_date == date(2026, 6, 10)


def test_closed_negative_with_reason() -> None:
    s = Doctor1stState(
        kind=TrackBStageKind.CLOSED_NEGATIVE,
        closed_at=date(2026, 6, 10),
        verdict="rejected",
        full_ru="ИМТ слишком высокий",
        full_uz="BMI juda yuqori",
    )
    assert s.verdict == "rejected"
    assert s.full_ru == "ИМТ слишком высокий"
