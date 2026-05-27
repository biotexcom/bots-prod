"""S54 — treatment demotion in sub-filter predicates."""

from __future__ import annotations

from datetime import datetime

from potential.models.enums import (
    CardMode,
    PriorityGroup,
    SubFilterKind,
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
from potential.services.track_state.filter_predicates import matches_sub_filter


def _row(
    *,
    track_b: AnalysisTrackState | None = None,
) -> CandidateRow:
    return CandidateRow(
        id=1,
        name="test",
        pipeline_added_at=datetime(2026, 4, 1),
        final=None,
        card_mode=CardMode.NORMAL,
        priority_group=PriorityGroup.TREATMENT,
        sort_key=(0, 0, 0.0, -1),
        period=PeriodState(),
        coke=CokeState(),
        track_b=track_b or AnalysisTrackState(kind=TrackStateKind.EMPTY),
        track_c=OtherTrackState(kind=TrackStateKind.EMPTY),
        track_d=DifTrackState(),
    )


class TestTreatmentDemotionSubFilter:
    def test_treatment_with_analyses_excludes_from_treatment_filter(self) -> None:
        row = _row(
            track_b=AnalysisTrackState(
                kind=TrackStateKind.TREATMENT_ACTIVE,
                analyses_kind=TrackBStageKind.ACTIVE,
            ),
        )
        assert not matches_sub_filter(SubFilterKind.TREATMENT, row)

    def test_treatment_with_analyses_matches_analyses_filter(self) -> None:
        row = _row(
            track_b=AnalysisTrackState(
                kind=TrackStateKind.TREATMENT_ACTIVE,
                analyses_kind=TrackBStageKind.ACTIVE,
            ),
        )
        assert matches_sub_filter(SubFilterKind.ANALYSES, row)

    def test_treatment_with_doctor_1st_matches_doctor_filter(self) -> None:
        row = _row(
            track_b=AnalysisTrackState(
                kind=TrackStateKind.TREATMENT_ACTIVE,
                doctor_1st_kind=TrackBStageKind.ACTIVE,
            ),
        )
        assert matches_sub_filter(SubFilterKind.DOCTOR, row)

    def test_treatment_with_doctor_2nd_matches_donor_filter(self) -> None:
        row = _row(
            track_b=AnalysisTrackState(
                kind=TrackStateKind.TREATMENT_ACTIVE,
                doctor_2nd_kind=TrackBStageKind.ACTIVE,
            ),
        )
        assert matches_sub_filter(SubFilterKind.DONOR, row)

    def test_pure_treatment_stays_in_treatment_filter(self) -> None:
        row = _row(
            track_b=AnalysisTrackState(kind=TrackStateKind.TREATMENT_ACTIVE),
        )
        assert matches_sub_filter(SubFilterKind.TREATMENT, row)

    def test_treatment_without_active_doctor_excludes_from_doctor_filter(self) -> None:
        row = _row(
            track_b=AnalysisTrackState(
                kind=TrackStateKind.TREATMENT_ACTIVE,
                doctor_1st_kind=TrackBStageKind.CLOSED_SUCCESS,
            ),
        )
        assert not matches_sub_filter(SubFilterKind.DOCTOR, row)
