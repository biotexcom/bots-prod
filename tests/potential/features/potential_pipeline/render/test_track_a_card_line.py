from __future__ import annotations

from datetime import date

from libs.i18n import _lang_var
from potential.features.potential_pipeline.render.track_a_line import (
    build_coke_track_line,
    build_track_a_lines,
)
from potential.models.enums import ReasonCode, TrackStateKind
from potential.models.track_state import PeriodTrackState

TODAY = date(2026, 5, 7)


class TestTrackALines:
    def test_empty_returns_no_lines(self) -> None:
        state = PeriodTrackState()
        assert build_track_a_lines(state, TODAY) == []

    def test_waiting_period_future(self) -> None:
        expected = date(2026, 5, 12)
        state = PeriodTrackState(kind=TrackStateKind.WAITING_PERIOD, expected=expected)
        lines = build_track_a_lines(state, TODAY)
        assert len(lines) == 1
        assert lines[0].text == "🟡 🌙 12 мая через 5 дн."
        assert lines[0].sort_date == date(2026, 5, 12)

    def test_waiting_period_today(self) -> None:
        state = PeriodTrackState(kind=TrackStateKind.WAITING_PERIOD, expected=TODAY)
        lines = build_track_a_lines(state, TODAY)
        assert lines[0].text == "🟡 🌙 сегодня"

    def test_waiting_period_overdue(self) -> None:
        expected = date(2026, 5, 5)
        state = PeriodTrackState(kind=TrackStateKind.WAITING_PERIOD, expected=expected)
        lines = build_track_a_lines(state, TODAY)
        assert lines[0].text.startswith("🟠")
        assert "⚠️" in lines[0].text
        assert "2 дн. назад" in lines[0].text

    def test_waiting_coke_shows_period_success_line(self) -> None:
        state = PeriodTrackState(
            kind=TrackStateKind.WAITING_COKE,
            period_date=date(2026, 5, 13),
        )
        lines = build_track_a_lines(state, TODAY)
        assert len(lines) == 1
        assert "🟢 🌙" in lines[0].text

    def test_coke_active_two_lines(self) -> None:
        state = PeriodTrackState(
            kind=TrackStateKind.COKE_ACTIVE,
            period_date=date(2026, 4, 12),
            coke_start=date(2026, 4, 13),
            coke_day=5,
        )
        lines = build_track_a_lines(state, TODAY)
        assert len(lines) == 2
        assert lines[0].text == "🟢 🌙 12 апр."
        assert "💊" in lines[1].text
        assert "5/21" in lines[1].text

    def test_coke_active_overdue(self) -> None:
        state = PeriodTrackState(
            kind=TrackStateKind.COKE_ACTIVE,
            period_date=date(2026, 4, 12),
            coke_start=date(2026, 4, 13),
            coke_day=25,
        )
        lines = build_track_a_lines(state, TODAY)
        assert "21/21" in lines[1].text
        assert "⚠️" in lines[1].text

    def test_closed_success_two_lines_actual_day_count(self) -> None:
        """Bug 5: closed coke must show actual days, not hardcoded 21/21."""
        state = PeriodTrackState(
            kind=TrackStateKind.CLOSED_SUCCESS,
            period_date=date(2026, 4, 12),
            coke_start=date(2026, 4, 13),
            closed_at=date(2026, 5, 3),
            closed_reason_code=ReasonCode.COKE_COURSE_FINISHED.value,
        )
        lines = build_track_a_lines(state, TODAY)
        assert len(lines) == 2
        assert lines[0].text == "🟢 🌙 12 апр."
        assert "🟢 💊" in lines[1].text
        assert "21/21" in lines[1].text  # (May 3 - Apr 13).days + 1 = 21

    def test_closed_success_actual_14_of_21(self) -> None:
        """Bug 5: coke finished after 14 days must show 14/21."""
        state = PeriodTrackState(
            kind=TrackStateKind.CLOSED_SUCCESS,
            period_date=date(2026, 4, 18),
            coke_start=date(2026, 4, 20),
            closed_at=date(2026, 5, 3),
        )
        lines = build_track_a_lines(state, TODAY)
        coke_line = next(tl for tl in lines if "💊" in tl.text)
        assert "14/21" in coke_line.text

    def test_closed_negative_coke_stopped_two_lines(self) -> None:
        state = PeriodTrackState(
            kind=TrackStateKind.CLOSED_NEGATIVE,
            period_date=date(2026, 4, 12),
            closed_at=date(2026, 4, 25),
            closed_reason_code=ReasonCode.STOPPED_COKE.value,
        )
        lines = build_track_a_lines(state, TODAY)
        assert len(lines) == 2
        assert lines[0].text == "🟢 🌙 12 апр."
        assert "❌ 💊" in lines[1].text

    def test_closed_negative_period_cancelled_one_line(self) -> None:
        state = PeriodTrackState(
            kind=TrackStateKind.CLOSED_NEGATIVE,
            closed_at=date(2026, 4, 12),
            closed_reason_code=ReasonCode.PERIOD_CANCELLED.value,
        )
        lines = build_track_a_lines(state, TODAY)
        assert len(lines) == 1
        assert "❌ 🌙" in lines[0].text

    def test_no_text_labels(self) -> None:
        expected = date(2026, 5, 12)
        state = PeriodTrackState(kind=TrackStateKind.WAITING_PERIOD, expected=expected)
        lines = build_track_a_lines(state, TODAY)
        assert "<b>" not in lines[0].text
        assert "Месячные" not in lines[0].text
        assert "Коки" not in lines[0].text

    def test_no_short_text(self) -> None:
        state = PeriodTrackState(
            kind=TrackStateKind.CLOSED_NEGATIVE,
            closed_at=date(2026, 4, 12),
            closed_reason_code=ReasonCode.PERIOD_CANCELLED.value,
            closed_reason_ru="Причина",
        )
        lines = build_track_a_lines(state, TODAY)
        assert "«" not in lines[0].text

    def test_uz_locale(self) -> None:
        _lang_var.set("uz")
        try:
            state = PeriodTrackState(kind=TrackStateKind.WAITING_PERIOD, expected=TODAY)
            lines = build_track_a_lines(state, TODAY)
            assert "bugun" in lines[0].text
            assert lines[0].text.startswith("🟡")
        finally:
            _lang_var.set("ru")

    def test_coke_boundary_day_21_no_overdue(self) -> None:
        state = PeriodTrackState(
            kind=TrackStateKind.COKE_ACTIVE,
            period_date=date(2026, 4, 12),
            coke_start=date(2026, 4, 13),
            coke_day=21,
        )
        lines = build_track_a_lines(state, TODAY)
        assert "21/21" in lines[1].text
        assert "⚠️" not in lines[1].text

    def test_coke_overdue_exact_count(self) -> None:
        state = PeriodTrackState(
            kind=TrackStateKind.COKE_ACTIVE,
            period_date=date(2026, 4, 12),
            coke_start=date(2026, 4, 13),
            coke_day=24,
        )
        lines = build_track_a_lines(state, TODAY)
        assert "21/21" in lines[1].text
        assert "3 дн. назад" in lines[1].text

    def test_coke_end_date_is_start_plus_20(self) -> None:
        state = PeriodTrackState(
            kind=TrackStateKind.COKE_ACTIVE,
            period_date=date(2026, 4, 12),
            coke_start=date(2026, 4, 13),
            coke_day=5,
        )
        lines = build_track_a_lines(state, TODAY)
        assert "3 мая" in lines[1].text

    def test_closed_success_no_period_date(self) -> None:
        state = PeriodTrackState(
            kind=TrackStateKind.CLOSED_SUCCESS,
            coke_start=date(2026, 4, 13),
            closed_at=date(2026, 5, 3),
            closed_reason_code=ReasonCode.COKE_COURSE_FINISHED.value,
        )
        lines = build_track_a_lines(state, TODAY)
        assert len(lines) == 1
        assert "🟢 💊" in lines[0].text

    def test_closed_success_capped_at_21_when_actual_exceeds(self) -> None:
        state = PeriodTrackState(
            kind=TrackStateKind.CLOSED_SUCCESS,
            period_date=date(2026, 4, 1),
            coke_start=date(2026, 4, 2),
            closed_at=date(2026, 4, 30),
        )
        lines = build_track_a_lines(state, TODAY)
        coke_line = next(tl for tl in lines if "💊" in tl.text)
        assert "21/21" in coke_line.text


class TestEditButtonStyle:
    def test_edit_button_styled_primary(self) -> None:
        from potential.features.potential_pipeline.render.main_card import _edit_button

        btn = _edit_button(contact_id=1, webapp_url="https://example.com")
        assert btn is not None
        assert btn.web_app is not None
        assert btn.style == "primary"


class TestCokeSortDate:
    def test_coke_sort_date_uses_end_day_not_start(self) -> None:
        state = PeriodTrackState(
            kind=TrackStateKind.COKE_ACTIVE,
            coke_start=date(2026, 5, 1),
            coke_day=10,
        )
        line = build_coke_track_line(state, date(2026, 5, 11))
        assert line is not None
        expected_end_day = date(2026, 5, 21)
        assert line.sort_date == expected_end_day


class TestTrackABlockquote:
    def test_blockquote_data_preserved(self) -> None:
        state = PeriodTrackState(
            kind=TrackStateKind.CLOSED_NEGATIVE,
            closed_at=date(2026, 4, 12),
            closed_reason_code=ReasonCode.PERIOD_CANCELLED.value,
            full_ru="Полный текст",
            full_uz="To'liq matn",
        )
        lines = build_track_a_lines(state, TODAY)
        assert lines[0].full_ru == "Полный текст"
        assert lines[0].full_uz == "To'liq matn"
