"""S57 Bugfix 1: priority.py uses only per-stage kinds (now per-stage boxes)."""

from __future__ import annotations

from datetime import date, datetime, timedelta

from apps.potential.models.analyses_state import AnalysesState
from apps.potential.models.doctor_1st_state import Doctor1stState
from apps.potential.models.doctor_2nd_state import Doctor2ndState
from apps.potential.models.enums import (
    CardMode,
    PriorityGroup,
    TrackBStageKind,
    TrackStateKind,
)
from apps.potential.models.list_page import CandidateRow
from apps.potential.models.track_state import (
    CokeState,
    DifTrackState,
    OtherTrackState,
    PeriodState,
)
from apps.potential.models.treatment_state import TreatmentState
from apps.potential.services.track_state.priority import (
    group_for_track,
    list_visible_tracks,
)

TODAY = date(2026, 5, 27)


def _row(
    *,
    analyses: AnalysesState | None = None,
    doctor_1st: Doctor1stState | None = None,
    doctor_2nd: Doctor2ndState | None = None,
    treatment: TreatmentState | None = None,
) -> CandidateRow:
    return CandidateRow(
        id=1,
        name="X",
        pipeline_added_at=datetime(2026, 4, 1),
        period=PeriodState(),
        coke=CokeState(),
        track_c=OtherTrackState(kind=TrackStateKind.EMPTY),
        track_d=DifTrackState(),
        final=None,
        card_mode=CardMode.NORMAL,
        priority_group=PriorityGroup.NEW,
        sort_key=(0, 0, 0.0, 0),
        analyses=analyses or AnalysesState(),
        doctor_1st=doctor_1st or Doctor1stState(),
        doctor_2nd=doctor_2nd or Doctor2ndState(),
        treatment=treatment or TreatmentState(),
    )


class TestListVisibleTracksPerStageOnly:
    """S57: list_visible_tracks uses per-stage kinds only."""

    def test_analyses_kind_active_visible(self) -> None:
        row = _row(
            analyses=AnalysesState(
                kind=TrackBStageKind.ACTIVE,
                appointment_date=TODAY + timedelta(days=5),
            )
        )
        assert "B" in list_visible_tracks(row)

    def test_doctor_1st_kind_active_visible(self) -> None:
        row = _row(doctor_1st=Doctor1stState(kind=TrackBStageKind.ACTIVE))
        assert "B" in list_visible_tracks(row)

    def test_treatment_kind_active_visible(self) -> None:
        row = _row(
            treatment=TreatmentState(
                kind=TrackBStageKind.ACTIVE,
                treatment_end_date=TODAY + timedelta(days=10),
            )
        )
        assert "B" in list_visible_tracks(row)

    def test_doctor_2nd_kind_active_visible(self) -> None:
        row = _row(doctor_2nd=Doctor2ndState(kind=TrackBStageKind.ACTIVE))
        assert "B" in list_visible_tracks(row)

    def test_all_per_stage_empty_not_visible(self) -> None:
        row = _row()
        assert "B" not in list_visible_tracks(row)


class TestGroupForTrackPerStageOnly:
    """S57: group_for_track uses per-stage kinds only."""

    def test_doctor_1st_active_returns_doctor_1st(self) -> None:
        row = _row(doctor_1st=Doctor1stState(kind=TrackBStageKind.ACTIVE))
        assert group_for_track(row, "B") == PriorityGroup.DOCTOR_1ST

    def test_doctor_2nd_active_returns_doctor_2nd(self) -> None:
        row = _row(doctor_2nd=Doctor2ndState(kind=TrackBStageKind.ACTIVE))
        assert group_for_track(row, "B") == PriorityGroup.DOCTOR_2ND

    def test_analyses_active_returns_analyses(self) -> None:
        row = _row(
            analyses=AnalysesState(
                kind=TrackBStageKind.ACTIVE,
                appointment_date=TODAY + timedelta(days=5),
            )
        )
        assert group_for_track(row, "B") == PriorityGroup.ANALYSES

    def test_treatment_active_returns_treatment(self) -> None:
        row = _row(
            treatment=TreatmentState(
                kind=TrackBStageKind.ACTIVE,
                treatment_end_date=TODAY + timedelta(days=10),
            )
        )
        assert group_for_track(row, "B") == PriorityGroup.TREATMENT

    def test_none_active_returns_idle(self) -> None:
        row = _row()
        assert group_for_track(row, "B") == PriorityGroup.IDLE

    def test_doctor_1st_wins_over_analyses(self) -> None:
        """Priority: doctor_1st checked first in the chain."""
        row = _row(
            analyses=AnalysesState(
                kind=TrackBStageKind.ACTIVE,
                appointment_date=TODAY + timedelta(days=5),
            ),
            doctor_1st=Doctor1stState(kind=TrackBStageKind.ACTIVE),
        )
        assert group_for_track(row, "B") == PriorityGroup.DOCTOR_1ST
