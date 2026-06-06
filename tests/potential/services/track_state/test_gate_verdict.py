"""compute_gate_verdict + min_open_action_days (Task 3)."""

from __future__ import annotations

from datetime import timedelta

from potential.services.track_state.gate_verdict import (
    compute_gate_verdict,
    min_open_action_days,
)

from .conftest import GATE_TODAY as TODAY


def test_fresh_row_is_fresh(make_fresh_cycle_row) -> None:
    assert compute_gate_verdict(make_fresh_cycle_row(), TODAY) == "fresh"


def test_idle_row_is_idle(make_idle_row) -> None:
    assert compute_gate_verdict(make_idle_row(), TODAY) == "idle"


def test_active_future_is_clean(make_active_track_c_row) -> None:
    row = make_active_track_c_row(end_date=TODAY + timedelta(days=2))
    assert compute_gate_verdict(row, TODAY) == "clean"


def test_active_today_is_clean(make_active_track_c_row) -> None:
    row = make_active_track_c_row(end_date=TODAY)  # due today, day not over
    assert compute_gate_verdict(row, TODAY) == "clean"


def test_active_past_is_overdue(make_active_track_c_row) -> None:
    row = make_active_track_c_row(end_date=TODAY - timedelta(days=1))
    assert compute_gate_verdict(row, TODAY) == "overdue"


def test_min_open_action_days_matches_track_c(make_active_track_c_row) -> None:
    row = make_active_track_c_row(end_date=TODAY + timedelta(days=3))
    assert min_open_action_days(row, TODAY) == 3


def test_two_active_tracks_take_the_most_urgent(make_two_active_tracks_row) -> None:
    # C overdue (-1), D future (+5): the gate must pick the SMALLEST (most
    # urgent) days-to-event, so one overdue action makes the whole row overdue.
    row = make_two_active_tracks_row(
        c_end_date=TODAY - timedelta(days=1),
        d_dif_date=TODAY + timedelta(days=5),
    )
    assert min_open_action_days(row, TODAY) == -1
    assert compute_gate_verdict(row, TODAY) == "overdue"
