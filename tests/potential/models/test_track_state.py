"""Frozen-dataclass invariants for the rich PeriodTrackState (S4)."""

from __future__ import annotations

from datetime import date

import pytest

from potential.models.enums import TrackStateKind
from potential.models.track_state import PeriodTrackState


def test_default_state_is_empty() -> None:
    s = PeriodTrackState()
    assert s.kind == TrackStateKind.EMPTY
    assert s.expected is None
    assert s.overdue_days == 0
    assert s.extension_count == 0
    assert s.waiting_event_id is None
    assert s.coke_start is None
    assert s.coke_day == 0
    assert s.coke_event_id is None
    assert s.closed_at is None
    assert s.closed_reason_code is None
    assert s.coke_total_days == 0
    assert s.closed_reason_ru == ""
    assert s.closed_reason_uz == ""


def test_waiting_period_state() -> None:
    s = PeriodTrackState(
        kind=TrackStateKind.WAITING_PERIOD,
        expected=date(2026, 4, 25),
        overdue_days=0,
        extension_count=2,
        waiting_event_id=7,
    )
    assert s.expected == date(2026, 4, 25)
    assert s.extension_count == 2


def test_state_is_frozen() -> None:
    s = PeriodTrackState()
    with pytest.raises((AttributeError, TypeError)):
        s.kind = TrackStateKind.WAITING_PERIOD  # type: ignore[misc]
