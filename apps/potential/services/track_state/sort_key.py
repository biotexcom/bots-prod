"""Compute sort_key for within-group list ordering."""

from __future__ import annotations

from datetime import date, timedelta

from apps.potential.common.constants import COKE_COURSE_DAYS
from apps.potential.models.enums import (
    FilterCategory,
    PriorityGroup,
)
from apps.potential.models.list_page import CandidateRow
from apps.potential.models.period_enums import CokeKind, PeriodKind
from apps.potential.services.track_state.priority import (
    group_for_track,
    is_d_flight,
    list_visible_tracks,
)


def _determining_track_date(row: CandidateRow, visible: list[str], today: date) -> int:  # noqa: C901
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
                _total = COKE_COURSE_DAYS * (1 + row.coke.extension_count)
                end = row.coke.coke_start + timedelta(days=_total - 1)
                return (end - today).days
        elif v == "B":
            from apps.potential.features.potential_pipeline.render.track_b_stage_view import (  # noqa: E501
                build_b_winner_line,
            )

            line = build_b_winner_line(row, today)
            if line is not None:
                return (line.sort_date - today).days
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
        _total = COKE_COURSE_DAYS * (1 + row.coke.extension_count)
        return (row.coke.coke_start + timedelta(days=_total - 1) - today).days
    if row.period.kind == PeriodKind.WAITING and row.period.expected is not None:
        return (row.period.expected - today).days
    return 0


def _track_b_sub_group(row: CandidateRow) -> int:
    """Sub-group by the winning B stage (button icon order treatment<doctor1<
    donor<analyses). One contact = one sub-group, chosen by `group_for_track`.
    """
    g = group_for_track(row, "B")
    if g == PriorityGroup.TREATMENT:
        return 0
    if g == PriorityGroup.DOCTOR_1ST:
        return 1
    if g == PriorityGroup.DOCTOR_2ND:
        return 2
    return 3  # ANALYSES (or no active B)


def _track_b_date(row: CandidateRow, today: date) -> int:
    from apps.potential.features.potential_pipeline.render.track_b_stage_view import (
        build_b_winner_line,
    )

    line = build_b_winner_line(row, today)
    return (line.sort_date - today).days if line is not None else 0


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


def track_days_to_event(row: CandidateRow, track: str, today: date) -> int:
    """Days-to-event for one ACTIVE track (negative = overdue).

    Reused by the obzvon gate (`min_open_action_days`) and the filtered sort so
    the two never drift. Mirrors the per-track date the filtered sort computes.
    """
    if track == "A":
        return _track_a_date(row, today)
    if track == "B":
        return _track_b_date(row, today)
    if track == "C":
        return (row.track_c.end_date - today).days if row.track_c.end_date else 0
    if track == "D":
        return _track_d_date(row, today)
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
