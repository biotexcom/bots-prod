"""Verify prev_close_reason fields exist on all track state models."""

from __future__ import annotations

from potential.models.doctor_1st_state import Doctor1stState
from potential.models.track_state import (
    AnalysisTrackState,
    CokeState,
    DifTrackState,
    OtherTrackState,
    PeriodState,
)


class TestPrevCloseFields:
    def test_period_state_has_prev_close_reason(self) -> None:
        s = PeriodState(prev_close_reason="period_started")
        assert s.prev_close_reason == "period_started"

    def test_period_state_default_none(self) -> None:
        assert PeriodState().prev_close_reason is None

    def test_coke_state_has_prev_close_reason(self) -> None:
        s = CokeState(prev_close_reason="coke_course_finished")
        assert s.prev_close_reason == "coke_course_finished"

    def test_analysis_state_has_prev_close_reason(self) -> None:
        s = AnalysisTrackState(prev_close_reason="retake")
        assert s.prev_close_reason == "retake"

    def test_other_state_has_prev_close_reason(self) -> None:
        s = OtherTrackState(prev_close_reason="done")
        assert s.prev_close_reason == "done"

    def test_dif_state_has_dif_prev_close(self) -> None:
        s = DifTrackState(dif_prev_close="injected")
        assert s.dif_prev_close == "injected"

    def test_dif_state_has_flight_prev_close(self) -> None:
        s = DifTrackState(flight_prev_close="flown")
        assert s.flight_prev_close == "flown"

    def test_doctor_1st_state_has_prev_close_reason(self) -> None:
        s = Doctor1stState(prev_close_reason=None)
        assert s.prev_close_reason is None
