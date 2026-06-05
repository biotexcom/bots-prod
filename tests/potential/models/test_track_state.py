"""Frozen-dataclass invariants for PeriodTrackState (S4) + DifTrackState (S16a)."""

from __future__ import annotations

import dataclasses
from datetime import date

import pytest

from potential.models.period_enums import PeriodKind
from potential.models.track_state import (
    DifTrackState,
    PeriodTrackState,
)


def test_default_state_is_empty() -> None:
    s = PeriodTrackState()
    assert s.period_kind == PeriodKind.EMPTY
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
        period_kind=PeriodKind.WAITING,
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
        s.period_kind = PeriodKind.WAITING  # type: ignore[misc]


# Phase S16a -- DifTrackState invariants


def test_dif_track_state_defaults() -> None:
    state = DifTrackState()
    assert state.dif_phase is None
    assert state.flight_phase is None
    assert state.dif_date is None
    assert state.flight_date is None
    assert state.dif_full_ru == ""
    assert state.dif_full_uz == ""
    assert state.flight_full_ru == ""
    assert state.flight_full_uz == ""


def test_dif_track_state_frozen() -> None:
    state = DifTrackState(dif_phase="injected", dif_date=date(2026, 5, 6))
    with pytest.raises(dataclasses.FrozenInstanceError):
        state.dif_phase = "skipped"  # type: ignore[misc]


def test_dif_track_state_with_both_phases() -> None:
    state = DifTrackState(
        dif_phase="injected",
        dif_date=date(2026, 5, 1),
        flight_phase="rescheduled",
        flight_date=date(2026, 5, 15),
    )
    assert state.dif_phase == "injected"
    assert state.flight_phase == "rescheduled"
