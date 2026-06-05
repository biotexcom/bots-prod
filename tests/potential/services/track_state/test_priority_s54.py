"""S54 — per-stage visibility and priority group.

Track B read from per-stage boxes (design §4, Level 1).
"""

from __future__ import annotations

from datetime import datetime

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
from potential.models.track_state import (
    AnalysisTrackState,
    CokeState,
    DifTrackState,
    OtherTrackState,
    PeriodState,
)
from potential.models.treatment_state import TreatmentState
from potential.services.track_state.priority import (
    group_for_track,
    list_visible_tracks,
)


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
        track_b=AnalysisTrackState(),  # transitional; field removed in D2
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


class TestPerStageVisibility:
    def test_closed_success_with_active_analyses_is_visible(self) -> None:
        row = _row(analyses=AnalysesState(kind=TrackBStageKind.ACTIVE))
        assert "B" in list_visible_tracks(row)

    def test_closed_success_all_closed_not_visible(self) -> None:
        row = _row(analyses=AnalysesState(kind=TrackBStageKind.CLOSED_SUCCESS))
        assert "B" not in list_visible_tracks(row)


class TestPerStagePriorityGroup:
    def test_treatment_active_with_analyses_returns_analyses(self) -> None:
        row = _row(
            analyses=AnalysesState(kind=TrackBStageKind.ACTIVE),
            treatment=TreatmentState(kind=TrackBStageKind.ACTIVE),
        )
        assert group_for_track(row, "B") == PriorityGroup.ANALYSES

    def test_treatment_active_with_doctor_1st_returns_doctor(self) -> None:
        row = _row(
            doctor_1st=Doctor1stState(kind=TrackBStageKind.ACTIVE),
            treatment=TreatmentState(kind=TrackBStageKind.ACTIVE),
        )
        assert group_for_track(row, "B") == PriorityGroup.DOCTOR_1ST

    def test_treatment_active_with_doctor_2nd_returns_doctor_2nd(self) -> None:
        row = _row(
            doctor_2nd=Doctor2ndState(kind=TrackBStageKind.ACTIVE),
            treatment=TreatmentState(kind=TrackBStageKind.ACTIVE),
        )
        assert group_for_track(row, "B") == PriorityGroup.DOCTOR_2ND

    def test_closed_success_with_active_analyses_returns_analyses(self) -> None:
        row = _row(analyses=AnalysesState(kind=TrackBStageKind.ACTIVE))
        assert group_for_track(row, "B") == PriorityGroup.ANALYSES

    def test_pure_treatment_returns_treatment(self) -> None:
        row = _row(treatment=TreatmentState(kind=TrackBStageKind.ACTIVE))
        assert group_for_track(row, "B") == PriorityGroup.TREATMENT
