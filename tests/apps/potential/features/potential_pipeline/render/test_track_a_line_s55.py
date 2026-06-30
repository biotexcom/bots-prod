"""S55 bugfix 1 — card coke counter for negative/zero total_days."""

from __future__ import annotations

from datetime import date

from apps.potential.features.potential_pipeline.render.track_a_line import (
    build_coke_lines,
)
from apps.potential.models.period_enums import CokeKind
from apps.potential.models.track_state import CokeState

TODAY = date(2026, 5, 28)


class TestCokeLinesNegativeDays:
    def test_stopped_zero_total_days_shows_counter(self) -> None:
        """STOPPED with coke_total_days=0 must show '0/21', not empty."""
        coke = CokeState(
            kind=CokeKind.STOPPED,
            coke_start=date(2026, 6, 5),
            closed_at=date(2026, 5, 27),
            coke_total_days=0,
            extension_count=0,
        )
        lines = build_coke_lines(coke, TODAY)
        assert len(lines) == 1
        assert "0/21" in lines[0].text

    def test_finished_before_start_shows_zero_counter(self) -> None:
        """FINISHED with closed_at < coke_start → counter shows 0/21."""
        coke = CokeState(
            kind=CokeKind.FINISHED,
            coke_start=date(2026, 6, 5),
            closed_at=date(2026, 5, 27),
            coke_total_days=0,
            extension_count=0,
        )
        lines = build_coke_lines(coke, TODAY)
        assert len(lines) == 1
        assert "0/21" in lines[0].text
