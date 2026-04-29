"""Phase S11 — PriorityGroup + compute_priority_group exhaustive cases."""

from __future__ import annotations

from datetime import date, datetime, timedelta

from hypothesis import given
from hypothesis import strategies as st

from potential.models.enums import CardMode, PriorityGroup, TrackStateKind
from potential.models.list_page import CandidateRow
from potential.models.track_state import (
    AnalysisTrackState,
    OtherTrackState,
    PeriodTrackState,
)
from potential.services.track_state.priority import (
    _TrackOrder,
    compute_priority_group,
    pick_hottest_track,
)


def _row(
    *,
    track_a: PeriodTrackState | None = None,
    track_b: AnalysisTrackState | None = None,
    track_c: OtherTrackState | None = None,
    mode: CardMode = CardMode.NORMAL,
) -> CandidateRow:
    return CandidateRow(
        id=1,
        name="X",
        pipeline_added_at=datetime(2026, 4, 1),
        track_a=track_a or PeriodTrackState(),
        track_b=track_b or AnalysisTrackState(),
        track_c=track_c or OtherTrackState(),
        final=None,
        card_mode=mode,
        priority_group=PriorityGroup.NEW,
        sort_key=(0, 0, 0.0, 0),
    )


TODAY = date(2026, 4, 27)


def test_rejected_mode_short_circuits() -> None:
    row = _row(mode=CardMode.REJECTED)
    assert compute_priority_group(row, TODAY) == PriorityGroup.REJECTED


def test_not_joined_mode_short_circuits() -> None:
    row = _row(mode=CardMode.NOT_JOINED)
    assert compute_priority_group(row, TODAY) == PriorityGroup.NOT_JOINED


def test_all_empty_is_new() -> None:
    row = _row()
    assert compute_priority_group(row, TODAY) == PriorityGroup.NEW


def test_all_closed_is_idle() -> None:
    row = _row(
        track_a=PeriodTrackState(
            kind=TrackStateKind.CLOSED_SUCCESS, closed_at=TODAY - timedelta(days=10)
        ),
        track_b=AnalysisTrackState(
            kind=TrackStateKind.CLOSED_NEGATIVE, closed_at=TODAY - timedelta(days=5)
        ),
    )
    assert compute_priority_group(row, TODAY) == PriorityGroup.IDLE


def test_waiting_period_only_groups_to_waiting_period() -> None:
    row = _row(
        track_a=PeriodTrackState(
            kind=TrackStateKind.WAITING_PERIOD,
            expected=TODAY + timedelta(days=3),
            overdue_days=0,
        )
    )
    assert compute_priority_group(row, TODAY) == PriorityGroup.WAITING_PERIOD


def test_coke_active_only_groups_to_coke() -> None:
    row = _row(
        track_a=PeriodTrackState(
            kind=TrackStateKind.COKE_ACTIVE,
            coke_start=TODAY - timedelta(days=9),
            coke_day=10,
        )
    )
    assert compute_priority_group(row, TODAY) == PriorityGroup.COKE


def test_analysis_active_groups_to_analyses() -> None:
    row = _row(
        track_b=AnalysisTrackState(
            kind=TrackStateKind.ANALYSIS_ACTIVE,
            appointment_date=TODAY + timedelta(days=2),
        )
    )
    assert compute_priority_group(row, TODAY) == PriorityGroup.ANALYSES


def test_treatment_active_groups_to_treatment() -> None:
    row = _row(
        track_b=AnalysisTrackState(
            kind=TrackStateKind.TREATMENT_ACTIVE,
            treatment_end_date=TODAY + timedelta(days=5),
        )
    )
    assert compute_priority_group(row, TODAY) == PriorityGroup.TREATMENT


def test_other_active_groups_to_other() -> None:
    row = _row(
        track_c=OtherTrackState(
            kind=TrackStateKind.OTHER_ACTIVE, end_date=TODAY + timedelta(days=10)
        ),
        mode=CardMode.OTHER_ACTIVE,
    )
    assert compute_priority_group(row, TODAY) == PriorityGroup.OTHER


def test_two_tracks_pick_hottest_period_overdue_wins_over_treatment_future() -> None:
    row = _row(
        track_a=PeriodTrackState(
            kind=TrackStateKind.WAITING_PERIOD,
            expected=TODAY - timedelta(days=7),
            overdue_days=7,
        ),
        track_b=AnalysisTrackState(
            kind=TrackStateKind.TREATMENT_ACTIVE,
            treatment_end_date=TODAY + timedelta(days=3),
        ),
    )
    assert compute_priority_group(row, TODAY) == PriorityGroup.WAITING_PERIOD


def test_two_tracks_treatment_overdue_wins_over_period_future() -> None:
    row = _row(
        track_a=PeriodTrackState(
            kind=TrackStateKind.WAITING_PERIOD,
            expected=TODAY + timedelta(days=5),
            overdue_days=0,
        ),
        track_b=AnalysisTrackState(
            kind=TrackStateKind.TREATMENT_ACTIVE,
            treatment_end_date=TODAY - timedelta(days=2),
            overdue_days=2,
        ),
    )
    assert compute_priority_group(row, TODAY) == PriorityGroup.TREATMENT


def test_tie_breaker_period_wins_over_analyses_at_same_offset() -> None:
    row = _row(
        track_a=PeriodTrackState(
            kind=TrackStateKind.WAITING_PERIOD,
            expected=TODAY - timedelta(days=5),
            overdue_days=5,
        ),
        track_b=AnalysisTrackState(
            kind=TrackStateKind.ANALYSIS_ACTIVE,
            appointment_date=TODAY - timedelta(days=5),
            overdue_days=5,
        ),
    )
    assert compute_priority_group(row, TODAY) == PriorityGroup.WAITING_PERIOD


@given(
    offset_a=st.integers(min_value=-30, max_value=30),
    offset_b=st.integers(min_value=-30, max_value=30),
)
def test_pick_hottest_property_smallest_offset_wins(
    offset_a: int, offset_b: int
) -> None:
    """Hottest = smallest days_to_event_zero. Tie-break: A > B (PM-S11-13)."""
    row = _row(
        track_a=PeriodTrackState(
            kind=TrackStateKind.WAITING_PERIOD,
            expected=TODAY + timedelta(days=offset_a),
            overdue_days=max(0, -offset_a),
        ),
        track_b=AnalysisTrackState(
            kind=TrackStateKind.TREATMENT_ACTIVE,
            treatment_end_date=TODAY + timedelta(days=offset_b),
            overdue_days=max(0, -offset_b),
        ),
    )
    hottest = pick_hottest_track(row, TODAY)
    if offset_a < offset_b:
        assert hottest == _TrackOrder.A
    elif offset_a > offset_b:
        assert hottest == _TrackOrder.B
    else:
        assert hottest == _TrackOrder.A
