"""S47 — new PriorityGroup values + group_for_track mapping.

Track B read from per-stage boxes (design §4, Level 1).
"""

from __future__ import annotations

from datetime import date, datetime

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
from potential.services.track_state.priority import (
    group_for_track,
    list_visible_tracks,
)

_TS = datetime(2026, 5, 1)


def _row(
    *,
    period: PeriodState | None = None,
    coke: CokeState | None = None,
    analyses: AnalysesState | None = None,
    doctor_1st: Doctor1stState | None = None,
    doctor_2nd: Doctor2ndState | None = None,
    treatment: TreatmentState | None = None,
    track_c: OtherTrackState | None = None,
    track_d: DifTrackState | None = None,
) -> CandidateRow:
    return CandidateRow(
        id=1,
        name="X",
        pipeline_added_at=_TS,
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


class TestNewPriorityGroupValues:
    def test_doctor_2nd_is_3(self) -> None:
        assert PriorityGroup.DOCTOR_2ND.value == 3

    def test_doctor_1st_is_4(self) -> None:
        assert PriorityGroup.DOCTOR_1ST.value == 4

    def test_treatment_is_5(self) -> None:
        assert PriorityGroup.TREATMENT.value == 5

    def test_analyses_is_6(self) -> None:
        assert PriorityGroup.ANALYSES.value == 6

    def test_coke_is_7(self) -> None:
        assert PriorityGroup.COKE.value == 7

    def test_idle_is_10(self) -> None:
        assert PriorityGroup.IDLE.value == 10


class TestGroupForTrackB:
    def test_treatment_active_returns_treatment(self) -> None:
        row = _row(treatment=TreatmentState(kind=TrackBStageKind.ACTIVE))
        assert group_for_track(row, "B") == PriorityGroup.TREATMENT

    def test_analysis_active_doctor_1st_returns_doctor_1st(self) -> None:
        row = _row(doctor_1st=Doctor1stState(kind=TrackBStageKind.ACTIVE))
        assert group_for_track(row, "B") == PriorityGroup.DOCTOR_1ST

    def test_analysis_active_appointment_returns_analyses(self) -> None:
        row = _row(analyses=AnalysesState(kind=TrackBStageKind.ACTIVE))
        assert group_for_track(row, "B") == PriorityGroup.ANALYSES

    def test_donor_verdict_returns_doctor_2nd(self) -> None:
        row = _row(doctor_2nd=Doctor2ndState(kind=TrackBStageKind.ACTIVE))
        assert group_for_track(row, "B") == PriorityGroup.DOCTOR_2ND


class TestListVisibleTracksNoExclusivity:
    """S47: all active tracks visible, no exclusivity rules."""

    def test_other_plus_period_both_visible(self) -> None:
        row = _row(
            period=PeriodState(kind=PeriodKind.WAITING, expected=date(2026, 6, 1)),
            track_c=OtherTrackState(kind=TrackStateKind.OTHER_ACTIVE),
        )
        visible = list_visible_tracks(row)
        assert "A" in visible
        assert "C" in visible

    def test_coke_plus_flight_both_visible(self) -> None:
        row = _row(
            coke=CokeState(kind=CokeKind.ACTIVE, coke_start=date(2026, 5, 1)),
            track_d=DifTrackState(
                flight_phase="rescheduled", flight_date=date(2026, 6, 1)
            ),
        )
        visible = list_visible_tracks(row)
        assert "A" in visible
        assert "D" in visible

    def test_all_four_tracks_visible(self) -> None:
        row = _row(
            period=PeriodState(kind=PeriodKind.WAITING, expected=date(2026, 6, 1)),
            analyses=AnalysesState(kind=TrackBStageKind.ACTIVE),
            track_c=OtherTrackState(kind=TrackStateKind.OTHER_ACTIVE),
            track_d=DifTrackState(
                flight_phase="rescheduled", flight_date=date(2026, 6, 1)
            ),
        )
        visible = list_visible_tracks(row)
        assert sorted(visible) == ["A", "B", "C", "D"]
