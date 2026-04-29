"""Phase S11 — compute_sort_key stable across renders (PM-S11-5)."""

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
from potential.services.track_state.priority import compute_priority_group
from potential.services.track_state.sort_key import compute_sort_key

TODAY = date(2026, 4, 27)


def _row(
    rid: int,
    *,
    pipeline_offset_days: int = 0,
    track_a: PeriodTrackState | None = None,
    mode: CardMode = CardMode.NORMAL,
) -> CandidateRow:
    base = CandidateRow(
        id=rid,
        name=f"row-{rid}",
        pipeline_added_at=datetime(2026, 4, 1) + timedelta(days=pipeline_offset_days),
        track_a=track_a or PeriodTrackState(),
        track_b=AnalysisTrackState(),
        track_c=OtherTrackState(),
        final=None,
        card_mode=mode,
        priority_group=PriorityGroup.NEW,
        sort_key=(0, 0, 0.0, 0),
    )
    import copy as _copy

    group = compute_priority_group(base, TODAY)
    with_group = _copy.replace(base, priority_group=group)
    sk = compute_sort_key(with_group, TODAY)
    return _copy.replace(with_group, sort_key=sk)


def test_overdue_period_sorts_before_future() -> None:
    overdue = _row(
        1,
        track_a=PeriodTrackState(
            kind=TrackStateKind.WAITING_PERIOD,
            expected=TODAY - timedelta(days=7),
            overdue_days=7,
        ),
    )
    future = _row(
        2,
        track_a=PeriodTrackState(
            kind=TrackStateKind.WAITING_PERIOD,
            expected=TODAY + timedelta(days=3),
        ),
    )
    keys = sorted([overdue, future], key=lambda r: r.sort_key)
    assert keys == [overdue, future]


def test_groups_ordered_new_before_waiting_before_rejected() -> None:
    new_row = _row(1)
    waiting = _row(
        2,
        track_a=PeriodTrackState(
            kind=TrackStateKind.WAITING_PERIOD,
            expected=TODAY + timedelta(days=2),
        ),
    )
    rejected = _row(3, mode=CardMode.REJECTED)
    keys = sorted([rejected, waiting, new_row], key=lambda r: r.sort_key)
    assert keys == [new_row, waiting, rejected]


def test_within_new_group_newer_pipeline_first() -> None:
    older = _row(1, pipeline_offset_days=0)
    newer = _row(2, pipeline_offset_days=10)
    keys = sorted([older, newer], key=lambda r: r.sort_key)
    assert keys == [newer, older]


def test_id_breaks_full_tie() -> None:
    a = _row(5)
    b = _row(99)
    keys = sorted([a, b], key=lambda r: r.sort_key)
    assert keys == [b, a]


def test_idle_and_new_have_different_sort_keys_at_same_pipeline_age() -> None:
    """PM-S11-24 regression — sort_key reads priority_group, not just (0,0,ts,-id)."""
    new_row = _row(1)
    # Single CLOSED → IDLE
    idle = _row(
        2,
        track_a=PeriodTrackState(
            kind=TrackStateKind.CLOSED_SUCCESS,
            closed_at=TODAY - timedelta(days=5),
        ),
    )
    assert new_row.sort_key[0] != idle.sort_key[0]


@given(
    rids=st.lists(
        st.integers(min_value=1, max_value=10_000), min_size=2, max_size=20, unique=True
    )
)
def test_sort_key_stable_across_invocations(rids: list[int]) -> None:
    """Same input → same key both times. Sort is total → no swap on re-render."""
    rows = [_row(rid) for rid in rids]
    keys_first = [r.sort_key for r in rows]
    keys_second = [compute_sort_key(r, TODAY) for r in rows]
    assert keys_first == keys_second
    sorted_first = sorted(rows, key=lambda r: r.sort_key)
    sorted_second = sorted(rows, key=lambda r: r.sort_key)
    assert [r.id for r in sorted_first] == [r.id for r in sorted_second]
