"""S55 bugfix 2 — list line uses extension_count for coke counter."""

from __future__ import annotations

from datetime import date, timedelta

from apps.potential.features.potential_pipeline.render.track_a_list_line import (
    build_track_a_list_line,
)
from apps.potential.models.period_enums import CokeKind
from apps.potential.models.track_state import CokeState, PeriodState

TODAY = date(2026, 5, 22)


class TestListLineExtensionCount:
    def test_extended_coke_shows_42(self) -> None:
        coke = CokeState(
            kind=CokeKind.ACTIVE,
            coke_start=TODAY - timedelta(days=11),
            coke_day=12,
            extension_count=1,
        )
        result = build_track_a_list_line(PeriodState(), coke, TODAY)
        assert result is not None
        assert "12/42" in result.text

    def test_extended_coke_overdue_suffix(self) -> None:
        coke = CokeState(
            kind=CokeKind.ACTIVE,
            coke_start=TODAY - timedelta(days=42),
            coke_day=43,
            extension_count=1,
        )
        result = build_track_a_list_line(PeriodState(), coke, TODAY)
        assert result is not None
        assert "42/42" in result.text

    def test_no_extension_still_shows_21(self) -> None:
        coke = CokeState(
            kind=CokeKind.ACTIVE,
            coke_start=TODAY - timedelta(days=10),
            coke_day=11,
            extension_count=0,
        )
        result = build_track_a_list_line(PeriodState(), coke, TODAY)
        assert result is not None
        assert "11/21" in result.text
