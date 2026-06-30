"""S47 — track C + D list_line return TrackLine | None."""

from __future__ import annotations

from datetime import date

from apps.potential.features.potential_pipeline.render.track_c_list_line import (
    build_track_c_list_line,
)
from apps.potential.features.potential_pipeline.render.track_d_list_line import (
    build_track_d_list_line,
)
from apps.potential.features.potential_pipeline.render.track_line import TrackLine
from apps.potential.models.enums import TrackStateKind
from apps.potential.models.track_state import DifTrackState, OtherTrackState

TODAY = date(2026, 5, 22)


class TestTrackC:
    def test_active_with_date_returns_trackline(self) -> None:
        state = OtherTrackState(
            kind=TrackStateKind.OTHER_ACTIVE,
            end_date=date(2026, 6, 1),
            full_ru="ждём справку",
            full_uz="ma'lumotnoma kutamiz",
        )
        result = build_track_c_list_line(state, TODAY)
        assert isinstance(result, TrackLine)
        assert "🔖" in result.text
        assert result.full_ru == "ждём справку"

    def test_active_without_date(self) -> None:
        state = OtherTrackState(
            kind=TrackStateKind.OTHER_ACTIVE,
            full_ru="что-то",
            full_uz="nimadir",
        )
        result = build_track_c_list_line(state, TODAY)
        assert isinstance(result, TrackLine)
        assert result.sort_date == TODAY

    def test_inactive_returns_none(self) -> None:
        state = OtherTrackState(kind=TrackStateKind.EMPTY)
        assert build_track_c_list_line(state, TODAY) is None


class TestTrackD:
    def test_flight_rescheduled(self) -> None:
        state = DifTrackState(
            flight_phase="rescheduled",
            flight_date=date(2026, 6, 1),
            flight_full_ru="задержка визы",
            flight_full_uz="viza kechikishi",
        )
        result = build_track_d_list_line(state, TODAY)
        assert isinstance(result, TrackLine)
        assert "✈️" in result.text
        assert result.full_ru == "задержка визы"

    def test_dif_rescheduled(self) -> None:
        state = DifTrackState(
            dif_phase="rescheduled",
            dif_date=date(2026, 6, 1),
            dif_full_ru="перенос ДИФ",
            dif_full_uz="DIF ko'chirildi",
        )
        result = build_track_d_list_line(state, TODAY)
        assert isinstance(result, TrackLine)
        assert "💉" in result.text
        assert result.full_ru == "перенос ДИФ"

    def test_flight_takes_priority_over_dif(self) -> None:
        state = DifTrackState(
            flight_phase="rescheduled",
            flight_date=date(2026, 6, 1),
            dif_phase="rescheduled",
            dif_date=date(2026, 6, 5),
        )
        result = build_track_d_list_line(state, TODAY)
        assert isinstance(result, TrackLine)
        assert "✈️" in result.text

    def test_inactive_returns_none(self) -> None:
        assert build_track_d_list_line(DifTrackState(), TODAY) is None
