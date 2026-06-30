from __future__ import annotations

from datetime import date

from apps.potential.features.potential_pipeline.render.track_c_line import (
    build_track_c_lines,
)
from apps.potential.models.enums import TrackStateKind
from apps.potential.models.track_state import OtherTrackState

TODAY = date(2026, 5, 7)


class TestTrackCLines:
    def test_empty(self) -> None:
        assert (
            build_track_c_lines(OtherTrackState(kind=TrackStateKind.EMPTY), TODAY) == []
        )

    def test_active_future(self) -> None:
        state = OtherTrackState(
            kind=TrackStateKind.OTHER_ACTIVE, end_date=date(2026, 5, 30)
        )
        lines = build_track_c_lines(state, TODAY)
        assert len(lines) == 1
        assert "🔖" in lines[0].text
        assert "через 23 дн." in lines[0].text

    def test_closed_success(self) -> None:
        state = OtherTrackState(
            kind=TrackStateKind.CLOSED_SUCCESS, closed_at=date(2026, 4, 20)
        )
        lines = build_track_c_lines(state, TODAY)
        assert lines[0].text == "🟢 🔖 20 апр."

    def test_closed_negative(self) -> None:
        state = OtherTrackState(
            kind=TrackStateKind.CLOSED_NEGATIVE,
            closed_at=date(2026, 4, 20),
            full_ru="Причина",
        )
        lines = build_track_c_lines(state, TODAY)
        assert "❌ 🔖" in lines[0].text
        assert lines[0].full_ru == "Причина"

    def test_no_text_labels(self) -> None:
        state = OtherTrackState(
            kind=TrackStateKind.OTHER_ACTIVE, end_date=date(2026, 5, 30)
        )
        lines = build_track_c_lines(state, TODAY)
        assert "Другое" not in lines[0].text
        assert "<b>" not in lines[0].text

    def test_no_short_text(self) -> None:
        state = OtherTrackState(
            kind=TrackStateKind.OTHER_ACTIVE,
            end_date=date(2026, 5, 30),
            description_ru="Кредит",
        )
        lines = build_track_c_lines(state, TODAY)
        assert "«" not in lines[0].text
