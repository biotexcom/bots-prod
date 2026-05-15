from __future__ import annotations

from datetime import date

from potential.features.potential_pipeline.render.track_b_line import (
    build_track_b_lines,
)
from potential.models.enums import TrackStateKind
from potential.models.track_state import AnalysisTrackState

TODAY = date(2026, 5, 7)


class TestTrackBLines:
    def test_empty(self) -> None:
        assert (
            build_track_b_lines(AnalysisTrackState(kind=TrackStateKind.EMPTY), TODAY)
            == []
        )

    def test_appointment_active_one_line(self) -> None:
        state = AnalysisTrackState(
            kind=TrackStateKind.ANALYSIS_ACTIVE,
            substage="appointment",
            appointment_date=date(2026, 5, 20),
        )
        lines = build_track_b_lines(state, TODAY)
        assert len(lines) == 1
        assert "🧪" in lines[0].text
        assert "через 13 дн." in lines[0].text

    def test_doctor_1st_waiting_two_lines(self) -> None:
        state = AnalysisTrackState(
            kind=TrackStateKind.ANALYSIS_ACTIVE,
            substage="doctor_1st_waiting",
            appointment_date=date(2026, 4, 20),
            submitted_at=date(2026, 5, 4),
        )
        lines = build_track_b_lines(state, TODAY)
        assert len(lines) == 2
        assert "🟢 🧪" in lines[0].text
        assert "🥼" in lines[1].text
        assert "⚠️" not in lines[1].text
        assert "3 дн. назад" in lines[1].text

    def test_treatment_active_two_lines(self) -> None:
        state = AnalysisTrackState(
            kind=TrackStateKind.TREATMENT_ACTIVE,
            appointment_date=date(2026, 4, 20),
            treatment_end_date=date(2026, 5, 12),
        )
        lines = build_track_b_lines(state, TODAY)
        assert len(lines) == 2
        assert "🟢 🧪" in lines[0].text
        assert "🤒" in lines[1].text
        assert "через 5 дн." in lines[1].text

    def test_closed_success_doctor_1st_no_treatment(self) -> None:
        state = AnalysisTrackState(
            kind=TrackStateKind.CLOSED_SUCCESS,
            substage="doctor_1st",
            appointment_date=date(2026, 4, 20),
            closed_at=date(2026, 4, 25),
        )
        lines = build_track_b_lines(state, TODAY)
        assert len(lines) == 2
        assert "🟢 🧪" in lines[0].text
        assert "🟢 🥼" in lines[1].text

    def test_closed_success_doctor_1st_with_treatment(self) -> None:
        state = AnalysisTrackState(
            kind=TrackStateKind.CLOSED_SUCCESS,
            substage="doctor_1st",
            appointment_date=date(2026, 4, 20),
            treatment_end_date=date(2026, 5, 10),
            closed_at=date(2026, 5, 25),
        )
        lines = build_track_b_lines(state, TODAY)
        assert len(lines) == 3
        assert "🟢 🧪" in lines[0].text
        assert "🟢 🤒" in lines[1].text
        assert "🟢 🥼" in lines[2].text

    def test_closed_negative_doctor_rejected(self) -> None:
        state = AnalysisTrackState(
            kind=TrackStateKind.CLOSED_NEGATIVE,
            substage="doctor_1st",
            appointment_date=date(2026, 4, 20),
            closed_at=date(2026, 4, 25),
        )
        lines = build_track_b_lines(state, TODAY)
        assert len(lines) == 2
        assert "🟢 🧪" in lines[0].text
        assert "🔴 🥼" in lines[1].text

    def test_donor_2nd_waiting_three_lines(self) -> None:
        state = AnalysisTrackState(
            kind=TrackStateKind.WAITING_DONOR_VERDICT,
            substage="donor_2nd_waiting",
            appointment_date=date(2026, 4, 20),
            donor_verdict_at=date(2026, 5, 4),
        )
        lines = build_track_b_lines(state, TODAY)
        assert len(lines) == 3
        assert "🟢 🧪" in lines[0].text
        assert "🟢 🥼" in lines[1].text
        assert "🥼🥼" in lines[2].text
        assert "⚠️" not in lines[2].text

    def test_closed_doctor_2nd_ok(self) -> None:
        state = AnalysisTrackState(
            kind=TrackStateKind.CLOSED_SUCCESS,
            substage="doctor_2nd",
            verdict="ok",
            appointment_date=date(2026, 4, 20),
            donor_verdict_at=date(2026, 4, 25),
            closed_at=date(2026, 4, 28),
        )
        lines = build_track_b_lines(state, TODAY)
        assert len(lines) == 3
        assert "🟢 🧪" in lines[0].text
        assert "🟢 🥼" in lines[1].text
        assert "🟢 🥼🥼" in lines[2].text

    def test_closed_doctor_2nd_rejected(self) -> None:
        state = AnalysisTrackState(
            kind=TrackStateKind.CLOSED_SUCCESS,
            substage="doctor_2nd",
            verdict="rejected",
            appointment_date=date(2026, 4, 20),
            donor_verdict_at=date(2026, 4, 25),
            closed_at=date(2026, 4, 28),
        )
        lines = build_track_b_lines(state, TODAY)
        assert len(lines) == 3
        assert "🔴 🥼🥼" in lines[2].text

    def test_closed_negative_no_show(self) -> None:
        state = AnalysisTrackState(
            kind=TrackStateKind.CLOSED_NEGATIVE,
            substage="appointment",
            appointment_date=date(2026, 4, 20),
            closed_at=date(2026, 4, 20),
        )
        lines = build_track_b_lines(state, TODAY)
        assert len(lines) == 1
        assert "❌ 🧪" in lines[0].text

    def test_closed_negative_treatment(self) -> None:
        state = AnalysisTrackState(
            kind=TrackStateKind.CLOSED_NEGATIVE,
            substage="treatment",
            appointment_date=date(2026, 4, 20),
            treatment_end_date=date(2026, 5, 10),
            closed_at=date(2026, 5, 10),
        )
        lines = build_track_b_lines(state, TODAY)
        assert len(lines) == 2
        assert "🟢 🧪" in lines[0].text
        assert "❌ 🤒" in lines[1].text

    def test_no_text_labels(self) -> None:
        state = AnalysisTrackState(
            kind=TrackStateKind.ANALYSIS_ACTIVE,
            substage="appointment",
            appointment_date=date(2026, 5, 20),
        )
        lines = build_track_b_lines(state, TODAY)
        assert "<b>" not in lines[0].text
        assert "Анализы" not in lines[0].text

    def test_no_short_text(self) -> None:
        state = AnalysisTrackState(
            kind=TrackStateKind.TREATMENT_ACTIVE,
            appointment_date=date(2026, 4, 20),
            treatment_end_date=date(2026, 5, 12),
            short_ru="Антибиотики",
        )
        lines = build_track_b_lines(state, TODAY)
        for line in lines:
            assert "«" not in line.text
