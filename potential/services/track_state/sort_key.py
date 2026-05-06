"""Compute sort_key for within-group list ordering."""

from __future__ import annotations

from datetime import date, timedelta

from potential.models.enums import PriorityGroup
from potential.models.list_page import CandidateRow
from potential.services.track_state.priority import (
    group_for_track,
    is_d_flight,
    list_visible_tracks,
)


def _determining_track_date(row: CandidateRow, visible: list[str], today: date) -> int:
    """Days-to-event for the highest-hierarchy visible track."""
    if not visible:
        return 0
    by_hierarchy = sorted(visible, key=lambda t: int(group_for_track(row, t)))
    for v in by_hierarchy:
        if v == "D":
            td = row.track_d
            if is_d_flight(td) and td.flight_date is not None:
                return (td.flight_date - today).days
            if td.dif_date is not None:
                return (td.dif_date - today).days
        elif v == "A":
            if row.track_a.expected is not None:
                return (row.track_a.expected - today).days
            if row.track_a.coke_start is not None:
                end = row.track_a.coke_start + timedelta(days=20)
                return (end - today).days
        elif v == "B":
            if row.track_b.donor_verdict_at is not None:
                return (row.track_b.donor_verdict_at - today).days
            if row.track_b.treatment_end_date is not None:
                return (row.track_b.treatment_end_date - today).days
            if row.track_b.result_date is not None:
                return (row.track_b.result_date - today).days
            if row.track_b.appointment_date is not None:
                return (row.track_b.appointment_date - today).days
        elif v == "C":
            if row.track_c.end_date is not None:
                return (row.track_c.end_date - today).days
    return 0


def compute_sort_key(row: CandidateRow, today: date) -> tuple[int, int, float, int]:
    """Return `(group_order, within_group_key, -pipeline_ts, -id)`."""
    group = row.priority_group
    pipeline_ts = -row.pipeline_added_at.timestamp()
    id_breaker = -row.id

    if group in (PriorityGroup.NEW, PriorityGroup.IDLE):
        return (int(group), 0, pipeline_ts, id_breaker)

    visible = list_visible_tracks(row)
    within = _determining_track_date(row, visible, today)
    return (int(group), within, pipeline_ts, id_breaker)
