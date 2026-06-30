"""compute_gate_verdict + min_open_action_days (Task 3 + yesterday-grace).

`compute_gate_verdict(row, today, entered_state_on)` gives the obzvon-gate
verdict for one roster girl. The grace (owner rule): a girl who entered the
fresh/idle state TODAY (Tashkent) does NOT lock обзвон — she is `clean` until
the next Tashkent day. `overdue` is due-date driven and is unaffected.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import timedelta

from apps.potential.models.list_page import CandidateRow
from apps.potential.services.track_state.gate_verdict import (
    compute_gate_verdict,
    min_open_action_days,
)

from .conftest import GATE_TODAY as TODAY

YESTERDAY = TODAY - timedelta(days=1)


def test_fresh_entered_yesterday_is_fresh(
    make_fresh_cycle_row: Callable[..., CandidateRow],
) -> None:
    assert compute_gate_verdict(make_fresh_cycle_row(), TODAY, YESTERDAY) == "fresh"


def test_fresh_entered_today_is_clean_grace(
    make_fresh_cycle_row: Callable[..., CandidateRow],
) -> None:
    assert compute_gate_verdict(make_fresh_cycle_row(), TODAY, TODAY) == "clean"


def test_idle_entered_yesterday_is_idle(
    make_idle_row: Callable[..., CandidateRow],
) -> None:
    assert compute_gate_verdict(make_idle_row(), TODAY, YESTERDAY) == "idle"


def test_idle_entered_today_is_clean_grace(
    make_idle_row: Callable[..., CandidateRow],
) -> None:
    assert compute_gate_verdict(make_idle_row(), TODAY, TODAY) == "clean"


def test_active_future_is_clean(
    make_active_track_c_row: Callable[..., CandidateRow],
) -> None:
    row = make_active_track_c_row(end_date=TODAY + timedelta(days=2))
    assert compute_gate_verdict(row, TODAY, YESTERDAY) == "clean"


def test_active_today_is_clean(
    make_active_track_c_row: Callable[..., CandidateRow],
) -> None:
    row = make_active_track_c_row(end_date=TODAY)  # due today, day not over
    assert compute_gate_verdict(row, TODAY, YESTERDAY) == "clean"


def test_overdue_due_yesterday_is_overdue_unaffected_by_grace(
    make_active_track_c_row: Callable[..., CandidateRow],
) -> None:
    # overdue is date-driven by the track due-date; the grace (which only saves
    # fresh/idle) must NOT save an overdue track even when entered_state_on=today.
    row = make_active_track_c_row(end_date=TODAY - timedelta(days=1))
    assert compute_gate_verdict(row, TODAY, TODAY) == "overdue"


def test_min_open_action_days_matches_track_c(
    make_active_track_c_row: Callable[..., CandidateRow],
) -> None:
    row = make_active_track_c_row(end_date=TODAY + timedelta(days=3))
    assert min_open_action_days(row, TODAY) == 3


def test_two_active_tracks_take_the_most_urgent(
    make_two_active_tracks_row: Callable[..., CandidateRow],
) -> None:
    # C overdue (-1), D future (+5): the gate must pick the SMALLEST (most
    # urgent) days-to-event, so one overdue action makes the whole row overdue.
    row = make_two_active_tracks_row(
        c_end_date=TODAY - timedelta(days=1),
        d_dif_date=TODAY + timedelta(days=5),
    )
    assert min_open_action_days(row, TODAY) == -1
    assert compute_gate_verdict(row, TODAY, TODAY) == "overdue"
