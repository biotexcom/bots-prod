from __future__ import annotations

from datetime import date

from libs.i18n import _lang_var
from potential.features.potential_pipeline.render.track_a_line import (
    build_coke_track_line,
    build_track_a_lines,
)
from potential.models.enums import ReasonCode
from potential.models.period_enums import CokeKind, PeriodKind
from potential.models.track_state import CokeState, PeriodState

TODAY = date(2026, 5, 7)


class TestTrackALines:
    def test_empty_returns_no_lines(self) -> None:
        assert build_track_a_lines(PeriodState(), CokeState(), TODAY) == []

    def test_waiting_period_future(self) -> None:
        expected = date(2026, 5, 12)
        lines = build_track_a_lines(
            PeriodState(kind=PeriodKind.WAITING, expected=expected), CokeState(), TODAY
        )
        assert len(lines) == 1
        assert lines[0].text == "🟡 🌙 12 мая через 5 дн."
        assert lines[0].sort_date == date(2026, 5, 12)

    def test_waiting_period_today(self) -> None:
        lines = build_track_a_lines(
            PeriodState(kind=PeriodKind.WAITING, expected=TODAY), CokeState(), TODAY
        )
        assert lines[0].text == "🟡 🌙 сегодня"

    def test_waiting_period_overdue(self) -> None:
        expected = date(2026, 5, 5)
        lines = build_track_a_lines(
            PeriodState(kind=PeriodKind.WAITING, expected=expected), CokeState(), TODAY
        )
        assert lines[0].text.startswith("🟠")
        assert "⚠️" in lines[0].text
        assert "2 дн. назад" in lines[0].text

    def test_waiting_coke_shows_period_success_line(self) -> None:
        lines = build_track_a_lines(
            PeriodState(kind=PeriodKind.STARTED, period_date=date(2026, 5, 13)),
            CokeState(kind=CokeKind.EMPTY),
            TODAY,
        )
        assert len(lines) == 1
        assert "🟢 🌙" in lines[0].text

    def test_coke_active_two_lines(self) -> None:
        lines = build_track_a_lines(
            PeriodState(kind=PeriodKind.STARTED, period_date=date(2026, 4, 12)),
            CokeState(kind=CokeKind.ACTIVE, coke_start=date(2026, 4, 13), coke_day=5),
            TODAY,
        )
        assert len(lines) == 2
        assert lines[0].text == "🟢 🌙 12 апр."
        assert "💊" in lines[1].text
        assert "5/21" in lines[1].text

    def test_coke_active_overdue(self) -> None:
        lines = build_track_a_lines(
            PeriodState(kind=PeriodKind.STARTED, period_date=date(2026, 4, 12)),
            CokeState(kind=CokeKind.ACTIVE, coke_start=date(2026, 4, 13), coke_day=25),
            TODAY,
        )
        assert "21/21" in lines[1].text
        assert "⚠️" in lines[1].text

    def test_closed_success_two_lines_actual_day_count(self) -> None:
        lines = build_track_a_lines(
            PeriodState(kind=PeriodKind.STARTED, period_date=date(2026, 4, 12)),
            CokeState(
                kind=CokeKind.FINISHED,
                coke_start=date(2026, 4, 13),
                closed_at=date(2026, 5, 3),
                closed_reason_code=ReasonCode.COKE_COURSE_FINISHED.value,
            ),
            TODAY,
        )
        assert len(lines) == 2
        assert lines[0].text == "🟢 🌙 12 апр."
        assert "🟢 💊" in lines[1].text
        assert "21/21" in lines[1].text

    def test_closed_success_actual_14_of_21(self) -> None:
        lines = build_track_a_lines(
            PeriodState(kind=PeriodKind.STARTED, period_date=date(2026, 4, 18)),
            CokeState(
                kind=CokeKind.FINISHED,
                coke_start=date(2026, 4, 20),
                closed_at=date(2026, 5, 3),
            ),
            TODAY,
        )
        coke_line = next(tl for tl in lines if "💊" in tl.text)
        assert "14/21" in coke_line.text

    def test_closed_negative_coke_stopped_two_lines(self) -> None:
        lines = build_track_a_lines(
            PeriodState(kind=PeriodKind.STARTED, period_date=date(2026, 4, 12)),
            CokeState(
                kind=CokeKind.STOPPED,
                closed_at=date(2026, 4, 25),
                closed_reason_code=ReasonCode.STOPPED_COKE.value,
            ),
            TODAY,
        )
        assert len(lines) == 2
        assert lines[0].text == "🟢 🌙 12 апр."
        assert "❌ 💊" in lines[1].text

    def test_closed_negative_period_cancelled_one_line(self) -> None:
        lines = build_track_a_lines(
            PeriodState(
                kind=PeriodKind.CANCELLED,
                closed_at=date(2026, 4, 12),
                closed_reason_code=ReasonCode.PERIOD_CANCELLED.value,
            ),
            CokeState(),
            TODAY,
        )
        assert len(lines) == 1
        assert "❌ 🌙" in lines[0].text

    def test_no_text_labels(self) -> None:
        expected = date(2026, 5, 12)
        lines = build_track_a_lines(
            PeriodState(kind=PeriodKind.WAITING, expected=expected), CokeState(), TODAY
        )
        assert "<b>" not in lines[0].text
        assert "Месячные" not in lines[0].text
        assert "Коки" not in lines[0].text

    def test_no_short_text(self) -> None:
        lines = build_track_a_lines(
            PeriodState(
                kind=PeriodKind.CANCELLED,
                closed_at=date(2026, 4, 12),
                closed_reason_code=ReasonCode.PERIOD_CANCELLED.value,
                closed_reason_ru="Причина",
            ),
            CokeState(),
            TODAY,
        )
        assert "«" not in lines[0].text

    def test_uz_locale(self) -> None:
        _lang_var.set("uz")
        try:
            lines = build_track_a_lines(
                PeriodState(kind=PeriodKind.WAITING, expected=TODAY), CokeState(), TODAY
            )
            assert "bugun" in lines[0].text
            assert lines[0].text.startswith("🟡")
        finally:
            _lang_var.set("ru")

    def test_coke_boundary_day_21_no_overdue(self) -> None:
        lines = build_track_a_lines(
            PeriodState(kind=PeriodKind.STARTED, period_date=date(2026, 4, 12)),
            CokeState(kind=CokeKind.ACTIVE, coke_start=date(2026, 4, 13), coke_day=21),
            TODAY,
        )
        assert "21/21" in lines[1].text
        assert "⚠️" not in lines[1].text

    def test_coke_overdue_exact_count(self) -> None:
        lines = build_track_a_lines(
            PeriodState(kind=PeriodKind.STARTED, period_date=date(2026, 4, 12)),
            CokeState(kind=CokeKind.ACTIVE, coke_start=date(2026, 4, 13), coke_day=24),
            TODAY,
        )
        assert "21/21" in lines[1].text
        assert "3 дн. назад" in lines[1].text

    def test_coke_end_date_is_start_plus_20(self) -> None:
        lines = build_track_a_lines(
            PeriodState(kind=PeriodKind.STARTED, period_date=date(2026, 4, 12)),
            CokeState(kind=CokeKind.ACTIVE, coke_start=date(2026, 4, 13), coke_day=5),
            TODAY,
        )
        assert "3 мая" in lines[1].text

    def test_closed_success_no_period_date(self) -> None:
        lines = build_track_a_lines(
            PeriodState(kind=PeriodKind.STARTED),
            CokeState(
                kind=CokeKind.FINISHED,
                coke_start=date(2026, 4, 13),
                closed_at=date(2026, 5, 3),
                closed_reason_code=ReasonCode.COKE_COURSE_FINISHED.value,
            ),
            TODAY,
        )
        assert len(lines) == 1
        assert "🟢 💊" in lines[0].text

    def test_closed_success_capped_at_21_when_actual_exceeds(self) -> None:
        lines = build_track_a_lines(
            PeriodState(kind=PeriodKind.STARTED, period_date=date(2026, 4, 1)),
            CokeState(
                kind=CokeKind.FINISHED,
                coke_start=date(2026, 4, 2),
                closed_at=date(2026, 4, 30),
            ),
            TODAY,
        )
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
        coke = CokeState(kind=CokeKind.ACTIVE, coke_start=date(2026, 5, 1), coke_day=10)
        line = build_coke_track_line(coke, date(2026, 5, 11))
        assert line is not None
        expected_end_day = date(2026, 5, 21)
        assert line.sort_date == expected_end_day


class TestTrackABlockquote:
    def test_blockquote_data_preserved(self) -> None:
        lines = build_track_a_lines(
            PeriodState(
                kind=PeriodKind.CANCELLED,
                closed_at=date(2026, 4, 12),
                closed_reason_code=ReasonCode.PERIOD_CANCELLED.value,
                full_ru="Полный текст",
                full_uz="To'liq matn",
            ),
            CokeState(),
            TODAY,
        )
        assert lines[0].full_ru == "Полный текст"
        assert lines[0].full_uz == "To'liq matn"


# ===== Phase S28: Render bug fixes =====


class TestS28RenderFixes:
    def test_waiting_period_carries_full_text(self) -> None:
        lines = build_track_a_lines(
            PeriodState(
                kind=PeriodKind.WAITING,
                expected=date(2026, 5, 29),
                full_ru="Врач сказал подождать две недели.",
                full_uz="Shifokor ikki hafta kutish kerak dedi.",
            ),
            CokeState(),
            TODAY,
        )
        assert len(lines) == 1
        assert lines[0].full_ru == "Врач сказал подождать две недели."
        assert lines[0].full_uz == "Shifokor ikki hafta kutish kerak dedi."

    def test_coke_active_extended_once(self) -> None:
        lines = build_track_a_lines(
            PeriodState(kind=PeriodKind.STARTED, period_date=date(2026, 5, 1)),
            CokeState(
                kind=CokeKind.ACTIVE,
                coke_start=date(2026, 5, 14),
                coke_day=10,
                extension_count=1,
            ),
            TODAY,
        )
        coke_line = next(tl for tl in lines if "💊" in tl.text)
        assert "10/42" in coke_line.text

    def test_coke_active_extended_twice(self) -> None:
        lines = build_track_a_lines(
            PeriodState(kind=PeriodKind.STARTED, period_date=date(2026, 5, 1)),
            CokeState(
                kind=CokeKind.ACTIVE,
                coke_start=date(2026, 5, 14),
                coke_day=10,
                extension_count=2,
            ),
            TODAY,
        )
        coke_line = next(tl for tl in lines if "💊" in tl.text)
        assert "10/63" in coke_line.text

    def test_coke_active_carries_full_text(self) -> None:
        lines = build_track_a_lines(
            PeriodState(kind=PeriodKind.STARTED, period_date=date(2026, 5, 1)),
            CokeState(
                kind=CokeKind.ACTIVE,
                coke_start=date(2026, 5, 14),
                coke_day=10,
                full_ru="Врач назначил ещё одну пачку.",
                full_uz="Shifokor yana bir pachka tayinladi.",
            ),
            TODAY,
        )
        coke_line = next(tl for tl in lines if "💊" in tl.text)
        assert coke_line.full_ru == "Врач назначил ещё одну пачку."
        assert coke_line.full_uz == "Shifokor yana bir pachka tayinladi."

    def test_closed_negative_stopped_coke_shows_counter(self) -> None:
        lines = build_track_a_lines(
            PeriodState(kind=PeriodKind.STARTED, period_date=date(2026, 5, 1)),
            CokeState(
                kind=CokeKind.STOPPED,
                coke_start=date(2026, 5, 15),
                closed_at=date(2026, 5, 21),
                closed_reason_code=ReasonCode.STOPPED_COKE.value,
                coke_total_days=7,
            ),
            TODAY,
        )
        coke_line = next(tl for tl in lines if "💊" in tl.text)
        assert "7/21" in coke_line.text

    def test_closed_negative_stopped_coke_counter_with_extension(self) -> None:
        lines = build_track_a_lines(
            PeriodState(kind=PeriodKind.STARTED, period_date=date(2026, 5, 1)),
            CokeState(
                kind=CokeKind.STOPPED,
                coke_start=date(2026, 5, 15),
                closed_at=date(2026, 6, 10),
                closed_reason_code=ReasonCode.STOPPED_COKE.value,
                coke_total_days=27,
                extension_count=1,
            ),
            TODAY,
        )
        coke_line = next(tl for tl in lines if "💊" in tl.text)
        assert "27/42" in coke_line.text

    def test_closed_success_counter_with_extension(self) -> None:
        lines = build_track_a_lines(
            PeriodState(kind=PeriodKind.STARTED, period_date=date(2026, 5, 1)),
            CokeState(
                kind=CokeKind.FINISHED,
                coke_start=date(2026, 5, 14),
                closed_at=date(2026, 6, 20),
                closed_reason_code=ReasonCode.COKE_COURSE_FINISHED.value,
                extension_count=1,
            ),
            TODAY,
        )
        coke_line = next(tl for tl in lines if "💊" in tl.text)
        assert "38/42" in coke_line.text

    def test_waiting_coke_carries_full_text(self) -> None:
        lines = build_track_a_lines(
            PeriodState(
                kind=PeriodKind.STARTED,
                period_date=date(2026, 5, 16),
                full_ru="муж в командировке",
                full_uz="eri safarda",
            ),
            CokeState(kind=CokeKind.EMPTY),
            TODAY,
        )
        assert len(lines) == 1
        assert lines[0].full_ru == "муж в командировке"
        assert lines[0].full_uz == "eri safarda"

    def test_closed_success_coke_line_carries_full_text(self) -> None:
        lines = build_track_a_lines(
            PeriodState(kind=PeriodKind.STARTED, period_date=date(2026, 5, 5)),
            CokeState(
                kind=CokeKind.FINISHED,
                coke_start=date(2026, 5, 6),
                closed_at=date(2026, 5, 27),
                coke_total_days=22,
                closed_reason_code=ReasonCode.COKE_COURSE_FINISHED.value,
                extension_count=0,
                full_ru="врач назначил",
                full_uz="shifokor tayinladi",
            ),
            TODAY,
        )
        coke_line = next(tl for tl in lines if "💊" in tl.text)
        assert coke_line.full_ru == "врач назначил"
        assert coke_line.full_uz == "shifokor tayinladi"


# ===== Phase S31: accordion isolation =====


class TestS31AccordionIsolation:
    def test_coke_active_period_line_uses_period_full(self) -> None:
        lines = build_track_a_lines(
            PeriodState(
                kind=PeriodKind.STARTED,
                period_date=date(2026, 5, 10),
                full_ru="Перенос из-за работы.",
                full_uz="Ish tufayli.",
            ),
            CokeState(
                kind=CokeKind.ACTIVE,
                coke_start=date(2026, 5, 11),
                coke_day=5,
                full_ru="Врач назначил ещё месяц.",
                full_uz="Shifokor yana bir oy.",
            ),
            TODAY,
        )
        assert len(lines) == 2
        assert lines[0].full_ru == "Перенос из-за работы."
        assert lines[1].full_ru == "Врач назначил ещё месяц."

    def test_coke_active_no_cross_contamination(self) -> None:
        lines = build_track_a_lines(
            PeriodState(
                kind=PeriodKind.STARTED,
                period_date=date(2026, 5, 10),
                full_ru="Перенос.",
            ),
            CokeState(kind=CokeKind.ACTIVE, coke_start=date(2026, 5, 11), coke_day=5),
            TODAY,
        )
        assert lines[0].full_ru == "Перенос."
        assert lines[1].full_ru == ""
