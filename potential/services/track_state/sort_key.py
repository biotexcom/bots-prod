"""Compute sort_key for within-group list ordering."""

from __future__ import annotations

from datetime import date, timedelta

from potential.models.enums import (
    FilterCategory,
    PriorityGroup,
    TrackBStageKind,
    TrackStateKind,
)
from potential.models.list_page import CandidateRow
from potential.models.period_enums import CokeKind, PeriodKind
from potential.services.track_state.coke_counter import _CYCLE_LENGTH
from potential.services.track_state.priority import (
    group_for_track,
    is_d_flight,
    list_visible_tracks,
)


def _determining_track_date(row: CandidateRow, visible: list[str], today: date) -> int:
    """Days-to-event for the determining track."""
    if not visible:
        return 0

    def _sort_key(t: str) -> int:
        g = int(group_for_track(row, t))
        if g == int(PriorityGroup.TREATMENT) and len(visible) > 1:
            return 999
        return g

    by_hierarchy = sorted(visible, key=_sort_key)
    for v in by_hierarchy:
        if v == "D":
            td = row.track_d
            if is_d_flight(td) and td.flight_date is not None:
                return (td.flight_date - today).days
            if td.dif_date is not None:
                return (td.dif_date - today).days
        elif v == "A":
            if row.period.expected is not None:
                return (row.period.expected - today).days
            if row.coke.coke_start is not None:
                _total = _CYCLE_LENGTH * (1 + row.coke.extension_count)
                end = row.coke.coke_start + timedelta(days=_total - 1)
                return (end - today).days
        elif v == "B":
            if row.track_b.donor_verdict_at is not None:
                return (row.track_b.donor_verdict_at - today).days
            if row.track_b.treatment_end_date is not None:
                return (row.track_b.treatment_end_date - today).days
            if row.track_b.doctor_1st_date is not None:
                return (row.track_b.doctor_1st_date - today).days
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


def _track_a_sub_group(row: CandidateRow) -> int:
    if row.coke.kind == CokeKind.ACTIVE:
        return 0
    return 1


def _track_a_date(row: CandidateRow, today: date) -> int:
    if row.coke.kind == CokeKind.ACTIVE and row.coke.coke_start is not None:
        _total = _CYCLE_LENGTH * (1 + row.coke.extension_count)
        return (row.coke.coke_start + timedelta(days=_total - 1) - today).days
    if row.period.kind == PeriodKind.WAITING and row.period.expected is not None:
        return (row.period.expected - today).days
    return 0


def _track_b_sub_group(row: CandidateRow) -> int:
    b = row.track_b
    if b.kind == TrackStateKind.TREATMENT_ACTIVE:
        return 0
    if b.kind == TrackStateKind.ANALYSIS_ACTIVE and (
        b.substage == "doctor_1st_waiting"
        or b.doctor_1st_kind == TrackBStageKind.ACTIVE
    ):
        return 1
    if b.kind == TrackStateKind.WAITING_DONOR_VERDICT:
        return 2
    return 3


def _track_b_date(row: CandidateRow, today: date) -> int:
    b = row.track_b
    if (
        b.kind == TrackStateKind.WAITING_DONOR_VERDICT
        and b.donor_verdict_at is not None
    ):
        return (b.donor_verdict_at - today).days
    if (
        b.kind == TrackStateKind.ANALYSIS_ACTIVE
        and (
            b.substage == "doctor_1st_waiting"
            or b.doctor_1st_kind == TrackBStageKind.ACTIVE
        )
        and b.doctor_1st_date is not None
    ):
        return (b.doctor_1st_date - today).days
    if b.kind == TrackStateKind.TREATMENT_ACTIVE and b.treatment_end_date is not None:
        return (b.treatment_end_date - today).days
    if b.kind == TrackStateKind.ANALYSIS_ACTIVE and b.appointment_date is not None:
        return (b.appointment_date - today).days
    return 0


def _track_d_sub_group(row: CandidateRow) -> int:
    if is_d_flight(row.track_d):
        return 0
    return 1


def _track_d_date(row: CandidateRow, today: date) -> int:
    td = row.track_d
    if is_d_flight(td) and td.flight_date is not None:
        return (td.flight_date - today).days
    if td.dif_date is not None:
        return (td.dif_date - today).days
    return 0


def compute_filtered_sort_key(
    row: CandidateRow, filter_: FilterCategory, today: date
) -> tuple[int, int, float, int]:
    """Filter-aware sort key: (sub_group, days_to_event, -pipeline_ts, -id).

    §8/§11: when filter active, group by matched sub-track icon
    (button icon order L→R = group order top→bottom), sort within
    group by date (overdue → today → future ascending).
    """
    pipeline_ts = -row.pipeline_added_at.timestamp()
    id_breaker = -row.id

    if filter_ == FilterCategory.TRACK_A:
        return (
            _track_a_sub_group(row),
            _track_a_date(row, today),
            pipeline_ts,
            id_breaker,
        )
    if filter_ == FilterCategory.TRACK_B:
        return (
            _track_b_sub_group(row),
            _track_b_date(row, today),
            pipeline_ts,
            id_breaker,
        )
    if filter_ == FilterCategory.TRACK_D:
        return (
            _track_d_sub_group(row),
            _track_d_date(row, today),
            pipeline_ts,
            id_breaker,
        )
    if filter_ == FilterCategory.TRACK_C:
        c_days = (row.track_c.end_date - today).days if row.track_c.end_date else 0
        return (0, c_days, pipeline_ts, id_breaker)
    return (0, 0, pipeline_ts, id_breaker)
