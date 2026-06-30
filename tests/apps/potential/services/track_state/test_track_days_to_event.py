"""track_days_to_event parity + build_candidate_row DRY extraction (Task 2)."""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime, timedelta

from apps.potential.models.list_page import CandidateRow, ContactRow
from apps.potential.services.track_state.fold import build_candidate_row
from apps.potential.services.track_state.sort_key import track_days_to_event

from .conftest import GATE_TODAY


def test_track_c_days_matches_end_date(
    make_active_track_c_row: Callable[..., CandidateRow],
) -> None:
    row = make_active_track_c_row(end_date=GATE_TODAY + timedelta(days=3))
    assert track_days_to_event(row, "C", GATE_TODAY) == 3


def test_track_c_days_overdue_is_negative(
    make_active_track_c_row: Callable[..., CandidateRow],
) -> None:
    row = make_active_track_c_row(end_date=GATE_TODAY - timedelta(days=2))
    assert track_days_to_event(row, "C", GATE_TODAY) == -2


def test_build_candidate_row_computes_group_and_sort_key() -> None:
    contact = ContactRow(
        id=42, name="x", pipeline_added_at=datetime(2026, 4, 1), program_type=None
    )
    row = build_candidate_row(contact, [], now=GATE_TODAY)
    assert row.id == 42
    # An empty-event contact folds to a concrete group + a computed sort_key
    # (not the (0, 0, 0.0, 0) placeholder the builder starts from).
    assert row.sort_key != (0, 0, 0.0, 0)
