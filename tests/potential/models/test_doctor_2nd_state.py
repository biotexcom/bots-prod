"""tests/potential/models/test_doctor_2nd_state.py"""

from __future__ import annotations

from datetime import date

from potential.models.doctor_2nd_state import Doctor2ndState
from potential.models.enums import TrackBStageKind


def test_default_empty():
    s = Doctor2ndState()
    assert s.kind == TrackBStageKind.EMPTY
    assert s.scheduled_date is None
    assert s.donor_verdict_at is None
    assert s.donor_full_ru == ""


def test_frozen():
    s = Doctor2ndState()
    try:
        s.kind = TrackBStageKind.ACTIVE  # type: ignore[misc]
        raise AssertionError("should be frozen")
    except AttributeError:
        pass


def test_closed_negative_with_donor_rejection():
    s = Doctor2ndState(
        kind=TrackBStageKind.CLOSED_NEGATIVE,
        closed_at=date(2026, 7, 20),
        verdict="rejected",
        donor_short_ru="Донор не подходит",
        donor_full_ru="Донорский материал не подходит",
        donor_full_uz="Donor materiali mos emas",
    )
    assert s.verdict == "rejected"
    assert s.donor_full_ru == "Донорский материал не подходит"
