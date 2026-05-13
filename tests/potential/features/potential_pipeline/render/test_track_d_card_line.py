from __future__ import annotations

from datetime import date

from potential.features.potential_pipeline.render.track_d_line import (
    build_track_d_lines,
)
from potential.models.track_state import DifTrackState

TODAY = date(2026, 5, 7)


class TestTrackDLines:
    def test_empty(self) -> None:
        assert build_track_d_lines(DifTrackState(), TODAY) == []

    def test_dif_rescheduled(self) -> None:
        state = DifTrackState(dif_phase="rescheduled", dif_date=date(2026, 5, 14))
        lines = build_track_d_lines(state, TODAY)
        assert len(lines) == 1
        assert "💉" in lines[0].text
        assert "через 7 дн." in lines[0].text

    def test_dif_injected(self) -> None:
        state = DifTrackState(dif_phase="injected", dif_date=date(2026, 5, 1))
        lines = build_track_d_lines(state, TODAY)
        assert "🟢 💉" in lines[0].text

    def test_dif_skipped(self) -> None:
        state = DifTrackState(dif_phase="skipped", dif_date=date(2026, 5, 1))
        lines = build_track_d_lines(state, TODAY)
        assert "❌ 💉" in lines[0].text

    def test_flight_rescheduled_uses_plane_not_party(self) -> None:
        state = DifTrackState(flight_phase="rescheduled", flight_date=date(2026, 5, 25))
        lines = build_track_d_lines(state, TODAY)
        assert "✈️" in lines[0].text
        assert "🎉" not in lines[0].text

    def test_flight_not_flown(self) -> None:
        state = DifTrackState(flight_phase="not_flown", flight_date=date(2026, 5, 25))
        lines = build_track_d_lines(state, TODAY)
        assert "❌ ✈️" in lines[0].text

    def test_dif_plus_flight(self) -> None:
        state = DifTrackState(
            dif_phase="injected",
            dif_date=date(2026, 5, 1),
            flight_phase="rescheduled",
            flight_date=date(2026, 5, 25),
        )
        lines = build_track_d_lines(state, TODAY)
        assert len(lines) == 2
        assert "🟢 💉" in lines[0].text
        assert "✈️" in lines[1].text

    def test_no_text_labels(self) -> None:
        state = DifTrackState(dif_phase="rescheduled", dif_date=date(2026, 5, 14))
        lines = build_track_d_lines(state, TODAY)
        assert "<b>" not in lines[0].text
        assert "ДИФ" not in lines[0].text

    def test_no_short_text(self) -> None:
        state = DifTrackState(
            dif_phase="rescheduled",
            dif_date=date(2026, 5, 14),
            dif_short_ru="Перенос",
        )
        lines = build_track_d_lines(state, TODAY)
        assert "«" not in lines[0].text

    def test_blockquote_data_preserved(self) -> None:
        state = DifTrackState(
            dif_phase="injected",
            dif_date=date(2026, 5, 1),
            dif_full_ru="Подробности",
            dif_full_uz="Batafsil",
        )
        lines = build_track_d_lines(state, TODAY)
        assert lines[0].full_ru == "Подробности"
