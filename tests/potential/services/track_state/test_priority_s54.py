"""S54 — per-stage visibility and priority group."""

from __future__ import annotations

from datetime import datetime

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
from potential.services.track_state.priority import (
    group_for_track,
    list_visible_tracks,
)


def _row(
    *,
    track_b: AnalysisTrackState | None = None,
) -> CandidateRow:
    return CandidateRow(
        id=1,
        name="X",
        pipeline_added_at=datetime(2026, 4, 1),
        period=PeriodState(),
        coke=CokeState(),
        track_b=track_b or AnalysisTrackState(kind=TrackStateKind.EMPTY),
        track_c=OtherTrackState(kind=TrackStateKind.EMPTY),
        track_d=DifTrackState(),
        final=None,
        card_mode=CardMode.NORMAL,
        priority_group=PriorityGroup.NEW,
        sort_key=(0, 0, 0.0, 0),
    )


class TestPerStageVisibility:
    def test_closed_success_with_active_analyses_is_visible(self) -> None:
        row = _row(
            track_b=AnalysisTrackState(
                kind=TrackStateKind.CLOSED_SUCCESS,
                analyses_kind=TrackBStageKind.ACTIVE,
            ),
        )
        assert "B" in list_visible_tracks(row)

    def test_closed_success_all_closed_not_visible(self) -> None:
        row = _row(
            track_b=AnalysisTrackState(
                kind=TrackStateKind.CLOSED_SUCCESS,
                analyses_kind=TrackBStageKind.CLOSED_SUCCESS,
            ),
        )
        assert "B" not in list_visible_tracks(row)


class TestPerStagePriorityGroup:
    def test_treatment_active_with_analyses_returns_analyses(self) -> None:
        row = _row(
            track_b=AnalysisTrackState(
                kind=TrackStateKind.TREATMENT_ACTIVE,
                analyses_kind=TrackBStageKind.ACTIVE,
            ),
        )
        assert group_for_track(row, "B") == PriorityGroup.ANALYSES

    def test_treatment_active_with_doctor_1st_returns_doctor(self) -> None:
        row = _row(
            track_b=AnalysisTrackState(
                kind=TrackStateKind.TREATMENT_ACTIVE,
                doctor_1st_kind=TrackBStageKind.ACTIVE,
            ),
        )
        assert group_for_track(row, "B") == PriorityGroup.DOCTOR_1ST

    def test_treatment_active_with_doctor_2nd_returns_doctor_2nd(self) -> None:
        row = _row(
            track_b=AnalysisTrackState(
                kind=TrackStateKind.TREATMENT_ACTIVE,
                doctor_2nd_kind=TrackBStageKind.ACTIVE,
            ),
        )
        assert group_for_track(row, "B") == PriorityGroup.DOCTOR_2ND

    def test_closed_success_with_active_analyses_returns_analyses(self) -> None:
        row = _row(
            track_b=AnalysisTrackState(
                kind=TrackStateKind.CLOSED_SUCCESS,
                analyses_kind=TrackBStageKind.ACTIVE,
            ),
        )
        assert group_for_track(row, "B") == PriorityGroup.ANALYSES

    def test_pure_treatment_returns_treatment(self) -> None:
        row = _row(
            track_b=AnalysisTrackState(
                kind=TrackStateKind.TREATMENT_ACTIVE,
                treatment_kind=TrackBStageKind.ACTIVE,
            ),
        )
        assert group_for_track(row, "B") == PriorityGroup.TREATMENT
