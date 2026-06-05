"""S22b — compute_filtered_sort_key: filter-aware sub-group ordering."""

from __future__ import annotations

import copy
from datetime import date, datetime, timedelta

from potential.models.analyses_state import AnalysesState
from potential.models.doctor_1st_state import Doctor1stState
from potential.models.doctor_2nd_state import Doctor2ndState
from potential.models.enums import (
    CardMode,
    FilterCategory,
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
from potential.services.track_state.sort_key import (
    compute_filtered_sort_key,
    compute_sort_key,
)

TODAY = date(2026, 5, 12)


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
        card_mode=CardMode.NORMAL,
        priority_group=PriorityGroup.NEW,
        sort_key=(0, 0, 0.0, 0),
        analyses=analyses or AnalysesState(),
        doctor_1st=doctor_1st or Doctor1stState(),
        doctor_2nd=doctor_2nd or Doctor2ndState(),
        treatment=treatment or TreatmentState(),
    )
    group = compute_priority_group(base)
    with_group = copy.replace(base, priority_group=group)
    sk = compute_sort_key(with_group, TODAY)
    return copy.replace(with_group, sort_key=sk)


class TestTrackAFilter:
    """TRACK_A [💊🌙]: coke sub-group before period sub-group."""

    def test_coke_before_period(self) -> None:
        coke = _row(
            1,
            period=PeriodState(kind=PeriodKind.STARTED),
            coke=CokeState(
                kind=CokeKind.ACTIVE, coke_day=10, coke_start=TODAY - timedelta(days=9)
            ),
        )
        period = _row(
            2,
            period=PeriodState(
                kind=PeriodKind.WAITING, expected=TODAY + timedelta(days=3)
            ),
            coke=CokeState(),
        )
        rows = sorted(
            [period, coke],
            key=lambda r: compute_filtered_sort_key(r, FilterCategory.TRACK_A, TODAY),
        )
        assert [r.id for r in rows] == [1, 2]

    def test_within_coke_overdue_before_future(self) -> None:
        overdue = _row(
            1,
            period=PeriodState(kind=PeriodKind.STARTED),
            coke=CokeState(
                kind=CokeKind.ACTIVE, coke_day=25, coke_start=TODAY - timedelta(days=24)
            ),
        )
        future = _row(
            2,
            period=PeriodState(kind=PeriodKind.STARTED),
            coke=CokeState(
                kind=CokeKind.ACTIVE, coke_day=5, coke_start=TODAY - timedelta(days=4)
            ),
        )
        rows = sorted(
            [future, overdue],
            key=lambda r: compute_filtered_sort_key(r, FilterCategory.TRACK_A, TODAY),
        )
        assert [r.id for r in rows] == [1, 2]

    def test_within_period_overdue_before_future(self) -> None:
        overdue = _row(
            1,
            period=PeriodState(
                kind=PeriodKind.WAITING,
                expected=TODAY - timedelta(days=5),
                overdue_days=5,
            ),
            coke=CokeState(),
        )
        future = _row(
            2,
            period=PeriodState(
                kind=PeriodKind.WAITING, expected=TODAY + timedelta(days=7)
            ),
            coke=CokeState(),
        )
        rows = sorted(
            [future, overdue],
            key=lambda r: compute_filtered_sort_key(r, FilterCategory.TRACK_A, TODAY),
        )
        assert [r.id for r in rows] == [1, 2]

    def test_tiebreaker_pipeline_added_at(self) -> None:
        older = _row(
            1,
            pipeline_offset_days=0,
            period=PeriodState(kind=PeriodKind.STARTED),
            coke=CokeState(
                kind=CokeKind.ACTIVE, coke_day=10, coke_start=TODAY - timedelta(days=9)
            ),
        )
        newer = _row(
            2,
            pipeline_offset_days=10,
            period=PeriodState(kind=PeriodKind.STARTED),
            coke=CokeState(
                kind=CokeKind.ACTIVE, coke_day=10, coke_start=TODAY - timedelta(days=9)
            ),
        )
        rows = sorted(
            [older, newer],
            key=lambda r: compute_filtered_sort_key(r, FilterCategory.TRACK_A, TODAY),
        )
        assert [r.id for r in rows] == [2, 1]


class TestTrackBFilter:
    """TRACK_B [🤒🥼🥼🥼🧪]: treatment → doctor_1st → verdict → analyses."""

    def test_treatment_before_doctor_before_analyses(self) -> None:
        treatment = _row(
            1,
            treatment=TreatmentState(
                kind=TrackBStageKind.ACTIVE,
                treatment_end_date=TODAY + timedelta(days=5),
            ),
        )
        verdict = _row(
            2,
            doctor_2nd=Doctor2ndState(
                kind=TrackBStageKind.ACTIVE,
                scheduled_date=TODAY + timedelta(days=10),
            ),
        )
        analyses = _row(
            3,
            analyses=AnalysesState(
                kind=TrackBStageKind.ACTIVE,
                appointment_date=TODAY + timedelta(days=3),
            ),
        )
        rows = sorted(
            [analyses, verdict, treatment],
            key=lambda r: compute_filtered_sort_key(r, FilterCategory.TRACK_B, TODAY),
        )
        assert [r.id for r in rows] == [1, 2, 3]

    def test_doctor_1st_waiting_in_doctor_group(self) -> None:
        doctor_1st = _row(
            1,
            doctor_1st=Doctor1stState(
                kind=TrackBStageKind.ACTIVE,
                scheduled_date=TODAY + timedelta(days=7),
            ),
        )
        analyses = _row(
            2,
            analyses=AnalysesState(
                kind=TrackBStageKind.ACTIVE,
                appointment_date=TODAY + timedelta(days=2),
            ),
        )
        rows = sorted(
            [analyses, doctor_1st],
            key=lambda r: compute_filtered_sort_key(r, FilterCategory.TRACK_B, TODAY),
        )
        assert [r.id for r in rows] == [1, 2]

    def test_doctor_1st_before_verdict_after_treatment(self) -> None:
        treatment = _row(
            1,
            treatment=TreatmentState(
                kind=TrackBStageKind.ACTIVE,
                treatment_end_date=TODAY + timedelta(days=3),
            ),
        )
        doctor_1st = _row(
            2,
            doctor_1st=Doctor1stState(
                kind=TrackBStageKind.ACTIVE,
                scheduled_date=TODAY + timedelta(days=5),
            ),
        )
        verdict = _row(
            3,
            doctor_2nd=Doctor2ndState(
                kind=TrackBStageKind.ACTIVE,
                scheduled_date=TODAY + timedelta(days=10),
            ),
        )
        rows = sorted(
            [verdict, doctor_1st, treatment],
            key=lambda r: compute_filtered_sort_key(r, FilterCategory.TRACK_B, TODAY),
        )
        assert [r.id for r in rows] == [1, 2, 3]

    def test_within_treatment_overdue_before_future(self) -> None:
        overdue = _row(
            1,
            treatment=TreatmentState(
                kind=TrackBStageKind.ACTIVE,
                treatment_end_date=TODAY - timedelta(days=3),
            ),
        )
        future = _row(
            2,
            treatment=TreatmentState(
                kind=TrackBStageKind.ACTIVE,
                treatment_end_date=TODAY + timedelta(days=7),
            ),
        )
        rows = sorted(
            [future, overdue],
            key=lambda r: compute_filtered_sort_key(r, FilterCategory.TRACK_B, TODAY),
        )
        assert [r.id for r in rows] == [1, 2]


class TestTrackDFilter:
    """TRACK_D [✈️💉]: flight → DIF."""

    def test_flight_before_dif(self) -> None:
        flight = _row(
            1,
            track_d=DifTrackState(
                dif_phase="injected",
                dif_date=TODAY - timedelta(days=10),
                flight_phase="rescheduled",
                flight_date=TODAY + timedelta(days=20),
            ),
        )
        dif = _row(
            2,
            track_d=DifTrackState(
                dif_phase="rescheduled",
                dif_date=TODAY + timedelta(days=5),
            ),
        )
        rows = sorted(
            [dif, flight],
            key=lambda r: compute_filtered_sort_key(r, FilterCategory.TRACK_D, TODAY),
        )
        assert [r.id for r in rows] == [1, 2]

    def test_within_flight_overdue_before_future(self) -> None:
        overdue = _row(
            1,
            track_d=DifTrackState(
                dif_phase="injected",
                flight_phase="rescheduled",
                flight_date=TODAY - timedelta(days=2),
            ),
        )
        future = _row(
            2,
            track_d=DifTrackState(
                dif_phase="injected",
                flight_phase="rescheduled",
                flight_date=TODAY + timedelta(days=15),
            ),
        )
        rows = sorted(
            [future, overdue],
            key=lambda r: compute_filtered_sort_key(r, FilterCategory.TRACK_D, TODAY),
        )
        assert [r.id for r in rows] == [1, 2]

    def test_within_dif_overdue_before_future(self) -> None:
        overdue = _row(
            1,
            track_d=DifTrackState(
                dif_phase="rescheduled",
                dif_date=TODAY - timedelta(days=3),
            ),
        )
        future = _row(
            2,
            track_d=DifTrackState(
                dif_phase="rescheduled",
                dif_date=TODAY + timedelta(days=10),
            ),
        )
        rows = sorted(
            [future, overdue],
            key=lambda r: compute_filtered_sort_key(r, FilterCategory.TRACK_D, TODAY),
        )
        assert [r.id for r in rows] == [1, 2]


class TestSingleGroupFilters:
    """NEW, TRACK_C, IDLE: single group, no sub-grouping."""

    def test_new_sorted_by_pipeline_added_at_desc(self) -> None:
        older = _row(1, pipeline_offset_days=0)
        newer = _row(2, pipeline_offset_days=10)
        rows = sorted(
            [older, newer],
            key=lambda r: compute_filtered_sort_key(r, FilterCategory.NEW, TODAY),
        )
        assert [r.id for r in rows] == [2, 1]

    def test_idle_sorted_by_pipeline_added_at_desc(self) -> None:
        older = _row(
            1,
            pipeline_offset_days=0,
            period=PeriodState(kind=PeriodKind.STARTED),
            coke=CokeState(kind=CokeKind.FINISHED, closed_at=TODAY - timedelta(days=5)),
        )
        newer = _row(
            2,
            pipeline_offset_days=10,
            period=PeriodState(
                kind=PeriodKind.CANCELLED, closed_at=TODAY - timedelta(days=3)
            ),
            coke=CokeState(),
        )
        rows = sorted(
            [older, newer],
            key=lambda r: compute_filtered_sort_key(r, FilterCategory.IDLE, TODAY),
        )
        assert [r.id for r in rows] == [2, 1]

    def test_track_c_sorted_by_end_date(self) -> None:
        overdue = _row(
            1,
            track_c=OtherTrackState(
                kind=TrackStateKind.OTHER_ACTIVE,
                end_date=TODAY - timedelta(days=3),
            ),
        )
        future = _row(
            2,
            track_c=OtherTrackState(
                kind=TrackStateKind.OTHER_ACTIVE,
                end_date=TODAY + timedelta(days=10),
            ),
        )
        rows = sorted(
            [future, overdue],
            key=lambda r: compute_filtered_sort_key(r, FilterCategory.TRACK_C, TODAY),
        )
        assert [r.id for r in rows] == [1, 2]

    def test_track_c_tiebreaker_pipeline_added_at(self) -> None:
        older = _row(
            1,
            pipeline_offset_days=0,
            track_c=OtherTrackState(
                kind=TrackStateKind.OTHER_ACTIVE,
                end_date=TODAY + timedelta(days=5),
            ),
        )
        newer = _row(
            2,
            pipeline_offset_days=10,
            track_c=OtherTrackState(
                kind=TrackStateKind.OTHER_ACTIVE,
                end_date=TODAY + timedelta(days=5),
            ),
        )
        rows = sorted(
            [older, newer],
            key=lambda r: compute_filtered_sort_key(r, FilterCategory.TRACK_C, TODAY),
        )
        assert [r.id for r in rows] == [2, 1]
