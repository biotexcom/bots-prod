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


# ===== Phase S28: Render bug fixes =====


class TestS28RenderFixes:
    def test_waiting_period_carries_full_text(self) -> None:
        """S28 Bug #2: WAITING_PERIOD TrackLine carries full text."""
        state = PeriodTrackState(
            kind=TrackStateKind.WAITING_PERIOD,
            expected=date(2026, 5, 29),
            full_ru="Врач сказал подождать две недели.",
            full_uz="Shifokor ikki hafta kutish kerak dedi.",
        )
        lines = build_track_a_lines(state, TODAY)
        assert len(lines) == 1
        assert lines[0].full_ru == "Врач сказал подождать две недели."
        assert lines[0].full_uz == "Shifokor ikki hafta kutish kerak dedi."

    def test_coke_active_extended_once(self) -> None:
        """S28 Bug #7: one extension -> end_day = start + 41, counter x/42."""
        state = PeriodTrackState(
            kind=TrackStateKind.COKE_ACTIVE,
            period_date=date(2026, 5, 1),
            coke_start=date(2026, 5, 14),
            coke_day=10,
            extension_count=1,
        )
        lines = build_track_a_lines(state, TODAY)
        coke_line = next(tl for tl in lines if "💊" in tl.text)
        assert "10/42" in coke_line.text

    def test_coke_active_extended_twice(self) -> None:
        """S28 Bug #7: two extensions -> counter x/63."""
        state = PeriodTrackState(
            kind=TrackStateKind.COKE_ACTIVE,
            period_date=date(2026, 5, 1),
            coke_start=date(2026, 5, 14),
            coke_day=10,
            extension_count=2,
        )
        lines = build_track_a_lines(state, TODAY)
        coke_line = next(tl for tl in lines if "💊" in tl.text)
        assert "10/63" in coke_line.text

    def test_coke_active_carries_full_text(self) -> None:
        """S28 Bug #8: COKE_ACTIVE TrackLine carries full text."""
        state = PeriodTrackState(
            kind=TrackStateKind.COKE_ACTIVE,
            period_date=date(2026, 5, 1),
            coke_start=date(2026, 5, 14),
            coke_day=10,
            full_ru="Врач назначил ещё одну пачку.",
            full_uz="Shifokor yana bir pachka tayinladi.",
        )
        lines = build_track_a_lines(state, TODAY)
        coke_line = next(tl for tl in lines if "💊" in tl.text)
        assert coke_line.full_ru == "Врач назначил ещё одну пачку."
        assert coke_line.full_uz == "Shifokor yana bir pachka tayinladi."

    def test_closed_negative_stopped_coke_shows_counter(self) -> None:
        """S28 Bug #9: STOPPED_COKE line must include actual/total counter."""
        state = PeriodTrackState(
            kind=TrackStateKind.CLOSED_NEGATIVE,
            period_date=date(2026, 5, 1),
            coke_start=date(2026, 5, 15),
            closed_at=date(2026, 5, 21),
            closed_reason_code=ReasonCode.STOPPED_COKE.value,
            coke_total_days=7,
        )
        lines = build_track_a_lines(state, TODAY)
        coke_line = next(tl for tl in lines if "💊" in tl.text)
        assert "7/21" in coke_line.text

    def test_closed_negative_stopped_coke_counter_with_extension(self) -> None:
        """S28 Bug #9: STOPPED_COKE counter uses extension_count for denominator."""
        state = PeriodTrackState(
            kind=TrackStateKind.CLOSED_NEGATIVE,
            period_date=date(2026, 5, 1),
            coke_start=date(2026, 5, 15),
            closed_at=date(2026, 6, 10),
            closed_reason_code=ReasonCode.STOPPED_COKE.value,
            coke_total_days=27,
            extension_count=1,
        )
        lines = build_track_a_lines(state, TODAY)
        coke_line = next(tl for tl in lines if "💊" in tl.text)
        assert "27/42" in coke_line.text

    def test_closed_success_counter_with_extension(self) -> None:
        """S28: CLOSED_SUCCESS counter uses extension_count for denominator."""
        state = PeriodTrackState(
            kind=TrackStateKind.CLOSED_SUCCESS,
            period_date=date(2026, 5, 1),
            coke_start=date(2026, 5, 14),
            closed_at=date(2026, 6, 20),
            closed_reason_code=ReasonCode.COKE_COURSE_FINISHED.value,
            extension_count=1,
        )
        lines = build_track_a_lines(state, TODAY)
        coke_line = next(tl for tl in lines if "💊" in tl.text)
        assert "38/42" in coke_line.text

    def test_waiting_coke_carries_full_text(self) -> None:
        state = PeriodTrackState(
            kind=TrackStateKind.WAITING_COKE,
            period_date=date(2026, 5, 16),
            full_ru="муж в командировке",
            full_uz="eri safarda",
        )
        lines = build_track_a_lines(state, TODAY)
        assert len(lines) == 1
        assert lines[0].full_ru == "муж в командировке"
        assert lines[0].full_uz == "eri safarda"

    def test_closed_success_coke_line_carries_full_text(self) -> None:
        state = PeriodTrackState(
            kind=TrackStateKind.CLOSED_SUCCESS,
            period_date=date(2026, 5, 5),
            coke_start=date(2026, 5, 6),
            closed_at=date(2026, 5, 27),
            coke_total_days=22,
            closed_reason_code=ReasonCode.COKE_COURSE_FINISHED.value,
            extension_count=0,
            full_ru="врач назначил",
            full_uz="shifokor tayinladi",
        )
        lines = build_track_a_lines(state, TODAY)
        coke_line = next(tl for tl in lines if "💊" in tl.text)
        assert coke_line.full_ru == "врач назначил"
        assert coke_line.full_uz == "shifokor tayinladi"
