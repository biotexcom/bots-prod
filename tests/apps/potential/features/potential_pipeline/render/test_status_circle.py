"""Unit tests for the 4-color status_circle function."""

from __future__ import annotations

from datetime import date

import pytest

from apps.potential.features.potential_pipeline.render.track_line import status_circle

TODAY = date(2026, 5, 23)


class TestStatusCircle:
    def test_on_time_first_cycle(self) -> None:
        assert status_circle(date(2026, 5, 30), TODAY) == "🟡"

    def test_same_day_is_on_time(self) -> None:
        assert status_circle(TODAY, TODAY) == "🟡"

    def test_overdue_first_cycle(self) -> None:
        assert status_circle(date(2026, 5, 20), TODAY) == "🟠"

    def test_success_prev_close_overrides_to_green(self) -> None:
        assert (
            status_circle(date(2026, 5, 20), TODAY, prev_close="period_started") == "🟢"
        )

    def test_success_prev_close_future_still_green(self) -> None:
        assert (
            status_circle(date(2026, 6, 1), TODAY, prev_close="coke_course_finished")
            == "🟢"
        )

    def test_cancel_prev_close_overrides_to_red_x(self) -> None:
        assert status_circle(date(2026, 6, 1), TODAY, prev_close="stopped_coke") == "❌"

    def test_cancel_prev_close_overdue_still_red_x(self) -> None:
        assert (
            status_circle(date(2026, 5, 20), TODAY, prev_close="period_cancelled")
            == "❌"
        )

    def test_none_prev_close_falls_through(self) -> None:
        assert status_circle(date(2026, 5, 30), TODAY, prev_close=None) == "🟡"

    @pytest.mark.parametrize(
        "reason",
        [
            "period_started",
            "coke_course_finished",
            "retake",
            "treatment_completed",
            "done",
            "injected",
            "flown",
        ],
        ids=lambda r: r,
    )
    def test_all_success_reasons(self, reason: str) -> None:
        assert status_circle(date(2026, 5, 20), TODAY, prev_close=reason) == "🟢"

    @pytest.mark.parametrize(
        "reason",
        [
            "period_cancelled",
            "stopped_coke",
            "not_treated",
            "other_cancelled",
            "skipped",
            "not_flown",
            "doctor_reject",
        ],
        ids=lambda r: r,
    )
    def test_all_cancel_reasons(self, reason: str) -> None:
        assert status_circle(date(2026, 5, 20), TODAY, prev_close=reason) == "❌"
