"""Phase S18a — compute_sort_key: per-group ordering + determining-track date."""

from __future__ import annotations

import copy
from datetime import date, datetime, timedelta

from hypothesis import given
from hypothesis import strategies as st

from potential.models.analyses_state import AnalysesState
from potential.models.doctor_1st_state import Doctor1stState
from potential.models.doctor_2nd_state import Doctor2ndState
from potential.models.enums import (
    CardMode,
    PriorityGroup,
    TrackBStageKind,
    TrackStateKind,
)
from potential.models.list_page import CandidateRow
from potential.models.period_enums import CokeKind, PeriodKind
from potential.models.track_state import (
    AnalysisTrackState,
    CokeState,
    DifTrackState,
    OtherTrackState,
    PeriodState,
)
from potential.models.treatment_state import TreatmentState
from potential.services.track_state.priority import compute_priority_group
from potential.services.track_state.sort_key import compute_sort_key

TODAY = date(2026, 5, 6)


def _row(
    rid: int,
    *,
    pipeline_offset_days: int = 0,
    period: PeriodState | None = None,
    coke: CokeState | None = None,
    analyses: AnalysesState | None = None,
    doctor_1st: Doctor1stState | None = None,
    doctor_2nd: Doctor2ndState | None = None,
    treatment: TreatmentState | None = None,
    track_c: OtherTrackState | None = None,
    track_d: DifTrackState | None = None,
    mode: CardMode = CardMode.NORMAL,
    is_fresh_cycle: bool = True,
) -> CandidateRow:
    base = CandidateRow(
        id=rid,
        name=f"row-{rid}",
        pipeline_added_at=datetime(2026, 4, 1) + timedelta(days=pipeline_offset_days),
        period=period or PeriodState(),
        coke=coke or CokeState(),
        track_b=AnalysisTrackState(),  # transitional; field removed in D2
        track_c=track_c or OtherTrackState(kind=TrackStateKind.EMPTY),
        track_d=track_d or DifTrackState(),
        final=None,
        card_mode=mode,
        priority_group=PriorityGroup.NEW,
        sort_key=(0, 0, 0.0, 0),
        is_fresh_cycle=is_fresh_cycle,
        analyses=analyses or AnalysesState(),
        doctor_1st=doctor_1st or Doctor1stState(),
        doctor_2nd=doctor_2nd or Doctor2ndState(),
        treatment=treatment or TreatmentState(),
    )
    group = compute_priority_group(base)
    with_group = copy.replace(base, priority_group=group)
    sk = compute_sort_key(with_group, TODAY)
    return copy.replace(with_group, sort_key=sk)


def test_hierarchy_order_new_before_final_before_dif() -> None:
    final = _row(
        1,
        track_d=DifTrackState(
            dif_phase="injected",
            dif_date=TODAY - timedelta(days=3),
            flight_phase="rescheduled",
            flight_date=TODAY + timedelta(days=10),
        ),
    )
    dif = _row(
        2,
        track_d=DifTrackState(
            dif_phase="rescheduled", dif_date=TODAY + timedelta(days=5)
        ),
    )
    new = _row(3)
    keys = sorted([new, dif, final], key=lambda r: r.sort_key)
    assert [r.id for r in keys] == [3, 1, 2]


def test_within_group_overdue_before_future() -> None:
    overdue = _row(
        1,
        period=PeriodState(
            kind=PeriodKind.WAITING, expected=TODAY - timedelta(days=7), overdue_days=7
        ),
        coke=CokeState(),
    )
    future = _row(
        2,
        period=PeriodState(kind=PeriodKind.WAITING, expected=TODAY + timedelta(days=3)),
        coke=CokeState(),
    )
    keys = sorted([future, overdue], key=lambda r: r.sort_key)
    assert [r.id for r in keys] == [1, 2]


def test_within_new_group_newer_pipeline_first() -> None:
    older = _row(1, pipeline_offset_days=0)
    newer = _row(2, pipeline_offset_days=10)
    keys = sorted([older, newer], key=lambda r: r.sort_key)
    assert [r.id for r in keys] == [2, 1]


def test_id_breaks_full_tie() -> None:
    a = _row(5)
    b = _row(99)
    keys = sorted([a, b], key=lambda r: r.sort_key)
    assert [r.id for r in keys] == [99, 5]


def test_idle_and_new_different_groups() -> None:
    new_row = _row(1, is_fresh_cycle=True)
    idle = _row(
        2,
        period=PeriodState(kind=PeriodKind.STARTED),
        coke=CokeState(kind=CokeKind.FINISHED, closed_at=TODAY - timedelta(days=5)),
        is_fresh_cycle=False,
    )
    assert new_row.sort_key[0] != idle.sort_key[0]


def test_treatment_before_coke_in_hierarchy() -> None:
    treatment = _row(
        1,
        treatment=TreatmentState(
            kind=TrackBStageKind.ACTIVE,
            treatment_end_date=TODAY + timedelta(days=5),
        ),
    )
    coke = _row(
        2,
        period=PeriodState(kind=PeriodKind.STARTED),
        coke=CokeState(
            kind=CokeKind.ACTIVE, coke_day=10, coke_start=TODAY - timedelta(days=9)
        ),
    )
    keys = sorted([coke, treatment], key=lambda r: r.sort_key)
    assert [r.id for r in keys] == [1, 2]


def test_doctor_2nd_within_key_uses_scheduled_date() -> None:
    """Within-group order for active врач2 uses scheduled_date (§4.1)."""
    overdue = _row(
        1,
        doctor_2nd=Doctor2ndState(
            kind=TrackBStageKind.ACTIVE, scheduled_date=date(2026, 4, 18)
        ),
    )
    soon = _row(
        2,
        doctor_2nd=Doctor2ndState(
            kind=TrackBStageKind.ACTIVE, scheduled_date=date(2026, 5, 12)
        ),
    )
    assert overdue.sort_key[1] < soon.sort_key[1]  # overdue first within group


@given(
    rids=st.lists(
        st.integers(min_value=1, max_value=10_000), min_size=2, max_size=20, unique=True
    )
)
def test_sort_key_stable(rids: list[int]) -> None:
    rows = [_row(rid) for rid in rids]
    keys_first = [r.sort_key for r in rows]
    keys_second = [compute_sort_key(r, TODAY) for r in rows]
    assert keys_first == keys_second


def test_new_group_sorts_before_final() -> None:
    assert int(PriorityGroup.NEW) < int(PriorityGroup.FINAL)


def test_priority_group_order_s19() -> None:
    expected_order = [
        PriorityGroup.NEW,
        PriorityGroup.FINAL,
        PriorityGroup.DIF,
        PriorityGroup.DOCTOR_2ND,
        PriorityGroup.DOCTOR_1ST,
        PriorityGroup.TREATMENT,
        PriorityGroup.ANALYSES,
        PriorityGroup.COKE,
        PriorityGroup.WAITING_PERIOD,
        PriorityGroup.OTHER,
        PriorityGroup.IDLE,
    ]
    actual_order = sorted(PriorityGroup, key=lambda g: int(g))
    assert actual_order == expected_order
