"""Frozen-dataclass invariants for DifTrackState (S16a)."""

from __future__ import annotations

import dataclasses
from datetime import date

import pytest

from apps.potential.models.track_state import DifTrackState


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
