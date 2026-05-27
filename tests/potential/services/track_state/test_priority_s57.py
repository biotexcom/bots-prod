"""S57 Bugfix 1: priority.py uses only per-stage kinds after old-path removal."""

from __future__ import annotations

from datetime import date, datetime, timedelta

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

TODAY = date(2026, 5, 27)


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


class TestListVisibleTracksPerStageOnly:
    """S57: list_visible_tracks uses per-stage kinds only (no b.kind in ACTIVE_B)."""

    def test_analyses_kind_active_visible(self) -> None:
        row = _row(track_b=AnalysisTrackState(
            analyses_kind=TrackBStageKind.ACTIVE,
            appointment_date=TODAY + timedelta(days=5),
        ))
        assert "B" in list_visible_tracks(row)

    def test_doctor_1st_kind_active_visible(self) -> None:
        row = _row(track_b=AnalysisTrackState(
            doctor_1st_kind=TrackBStageKind.ACTIVE,
        ))
        assert "B" in list_visible_tracks(row)

    def test_treatment_kind_active_visible(self) -> None:
        row = _row(track_b=AnalysisTrackState(
            treatment_kind=TrackBStageKind.ACTIVE,
            treatment_end_date=TODAY + timedelta(days=10),
        ))
        assert "B" in list_visible_tracks(row)

    def test_doctor_2nd_kind_active_visible(self) -> None:
        row = _row(track_b=AnalysisTrackState(
            doctor_2nd_kind=TrackBStageKind.ACTIVE,
        ))
        assert "B" in list_visible_tracks(row)

    def test_all_per_stage_empty_not_visible(self) -> None:
        row = _row(track_b=AnalysisTrackState(kind=TrackStateKind.EMPTY))
        assert "B" not in list_visible_tracks(row)


class TestGroupForTrackPerStageOnly:
    """S57: group_for_track uses per-stage kinds only (old b.kind path removed)."""

    def test_doctor_1st_active_returns_doctor_1st(self) -> None:
        row = _row(track_b=AnalysisTrackState(
            doctor_1st_kind=TrackBStageKind.ACTIVE,
        ))
        assert group_for_track(row, "B") == PriorityGroup.DOCTOR_1ST

    def test_doctor_2nd_active_returns_doctor_2nd(self) -> None:
        row = _row(track_b=AnalysisTrackState(
            doctor_2nd_kind=TrackBStageKind.ACTIVE,
        ))
        assert group_for_track(row, "B") == PriorityGroup.DOCTOR_2ND

    def test_analyses_active_returns_analyses(self) -> None:
        row = _row(track_b=AnalysisTrackState(
            analyses_kind=TrackBStageKind.ACTIVE,
            appointment_date=TODAY + timedelta(days=5),
        ))
        assert group_for_track(row, "B") == PriorityGroup.ANALYSES

    def test_treatment_active_returns_treatment(self) -> None:
        row = _row(track_b=AnalysisTrackState(
            treatment_kind=TrackBStageKind.ACTIVE,
            treatment_end_date=TODAY + timedelta(days=10),
        ))
        assert group_for_track(row, "B") == PriorityGroup.TREATMENT

    def test_none_active_returns_idle(self) -> None:
        row = _row(track_b=AnalysisTrackState(kind=TrackStateKind.EMPTY))
        assert group_for_track(row, "B") == PriorityGroup.IDLE

    def test_doctor_1st_wins_over_analyses(self) -> None:
        """Priority: doctor_1st checked first in the chain."""
        row = _row(track_b=AnalysisTrackState(
            analyses_kind=TrackBStageKind.ACTIVE,
            doctor_1st_kind=TrackBStageKind.ACTIVE,
            appointment_date=TODAY + timedelta(days=5),
        ))
        assert group_for_track(row, "B") == PriorityGroup.DOCTOR_1ST
