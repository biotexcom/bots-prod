from __future__ import annotations

from datetime import date

import pytest

from apps.potential.features.potential_pipeline.render.track_a_line import (
    build_coke_lines,
    build_coke_track_line,
    build_period_lines,
    build_track_a_lines,
)
from apps.potential.models.period_enums import CokeKind, PeriodKind
from apps.potential.models.track_state import CokeState, PeriodState
from libs.core.i18n import _lang_var

TODAY = date(2026, 5, 18)


class TestBuildPeriodLines:
    def test_empty_returns_no_lines(self) -> None:
        assert build_period_lines(PeriodState(), TODAY) == []

    def test_waiting_future(self) -> None:
        period = PeriodState(kind=PeriodKind.WAITING, expected=date(2026, 5, 20))
        lines = build_period_lines(period, TODAY)
        assert len(lines) == 1
        assert lines[0].text == "🟡 🌙 20 мая через 2 дн."
        assert lines[0].sort_date == date(2026, 5, 20)

    def test_waiting_today(self) -> None:
        period = PeriodState(kind=PeriodKind.WAITING, expected=TODAY)
        lines = build_period_lines(period, TODAY)
        assert len(lines) == 1
        assert lines[0].text == "🟡 🌙 сегодня"

    def test_waiting_overdue(self) -> None:
        period = PeriodState(kind=PeriodKind.WAITING, expected=date(2026, 5, 15))
        lines = build_period_lines(period, TODAY)
        assert len(lines) == 1
        assert lines[0].text.startswith("🟠")
        assert "⚠️" in lines[0].text
        assert "3 дн. назад" in lines[0].text

    def test_waiting_with_accordion(self) -> None:
        period = PeriodState(
            kind=PeriodKind.WAITING,
            expected=date(2026, 5, 25),
            full_ru="Перенесли на неделю",
            full_uz="Bir hafta ko'chirildi",
        )
        lines = build_period_lines(period, TODAY)
        assert lines[0].full_ru == "Перенесли на неделю"
        assert lines[0].full_uz == "Bir hafta ko'chirildi"

    def test_waiting_no_expected_returns_empty(self) -> None:
        period = PeriodState(kind=PeriodKind.WAITING, expected=None)
        assert build_period_lines(period, TODAY) == []

    def test_started(self) -> None:
        period = PeriodState(kind=PeriodKind.STARTED, period_date=date(2026, 5, 10))
        lines = build_period_lines(period, TODAY)
        assert len(lines) == 1
        assert lines[0].text == "🟢 🌙 10 мая"
        assert lines[0].sort_date == date(2026, 5, 10)

    def test_started_with_accordion(self) -> None:
        period = PeriodState(
            kind=PeriodKind.STARTED,
            period_date=date(2026, 5, 10),
            full_ru="Задержка, месячные придут позже",
            full_uz="Kechikish",
        )
        lines = build_period_lines(period, TODAY)
        assert lines[0].full_ru == "Задержка, месячные придут позже"
        assert lines[0].full_uz == "Kechikish"

    def test_started_no_period_date_returns_empty(self) -> None:
        period = PeriodState(kind=PeriodKind.STARTED, period_date=None)
        assert build_period_lines(period, TODAY) == []

    def test_cancelled(self) -> None:
        period = PeriodState(kind=PeriodKind.CANCELLED, closed_at=date(2026, 5, 16))
        lines = build_period_lines(period, TODAY)
        assert len(lines) == 1
        assert lines[0].text == "❌ 🌙 16 мая"
        assert lines[0].sort_date == date(2026, 5, 16)

    def test_cancelled_with_accordion(self) -> None:
        period = PeriodState(
            kind=PeriodKind.CANCELLED,
            closed_at=date(2026, 5, 16),
            full_ru="Девушка заболела",
            full_uz="Qiz kasal bo'ldi",
        )
        lines = build_period_lines(period, TODAY)
        assert lines[0].full_ru == "Девушка заболела"
        assert lines[0].full_uz == "Qiz kasal bo'ldi"

    def test_cancelled_no_closed_at_returns_empty(self) -> None:
        period = PeriodState(kind=PeriodKind.CANCELLED, closed_at=None)
        assert build_period_lines(period, TODAY) == []

    def test_uz_locale(self) -> None:
        _lang_var.set("uz")
        try:
            period = PeriodState(kind=PeriodKind.WAITING, expected=TODAY)
            lines = build_period_lines(period, TODAY)
            assert "bugun" in lines[0].text
            assert lines[0].text.startswith("🟡")
        finally:
            _lang_var.set("ru")


class TestBuildCokeLines:
    def test_empty_returns_no_lines(self) -> None:
        assert build_coke_lines(CokeState(), TODAY) == []

    def test_active_on_time(self) -> None:
        coke = CokeState(kind=CokeKind.ACTIVE, coke_start=date(2026, 5, 12), coke_day=7)
        lines = build_coke_lines(coke, TODAY)
        assert len(lines) == 1
        assert "💊" in lines[0].text
        assert "7/21" in lines[0].text
        assert lines[0].text.startswith("🟡")
        end_day = date(2026, 6, 1)
        assert lines[0].sort_date == end_day

    def test_active_overdue(self) -> None:
        coke = CokeState(
            kind=CokeKind.ACTIVE, coke_start=date(2026, 4, 20), coke_day=29
        )
        lines = build_coke_lines(coke, TODAY)
        assert "21/21" in lines[0].text
        assert "⚠️" in lines[0].text
        assert "8 дн. назад" in lines[0].text
        assert lines[0].text.startswith("🟠")

    def test_active_boundary_day_21_no_overdue(self) -> None:
        coke = CokeState(
            kind=CokeKind.ACTIVE, coke_start=date(2026, 4, 28), coke_day=21
        )
        lines = build_coke_lines(coke, TODAY)
        assert "21/21" in lines[0].text
        assert "⚠️" not in lines[0].text

    def test_active_boundary_day_22_first_overdue(self) -> None:
        coke = CokeState(
            kind=CokeKind.ACTIVE, coke_start=date(2026, 4, 28), coke_day=22
        )
        lines = build_coke_lines(coke, TODAY)
        assert "21/21" in lines[0].text
        assert "⚠️" in lines[0].text
        assert "1 дн. назад" in lines[0].text

    def test_active_extended(self) -> None:
        coke = CokeState(
            kind=CokeKind.ACTIVE,
            coke_start=date(2026, 5, 12),
            coke_day=7,
            extension_count=1,
        )
        lines = build_coke_lines(coke, TODAY)
        assert "7/42" in lines[0].text

    def test_active_with_accordion(self) -> None:
        coke = CokeState(
            kind=CokeKind.ACTIVE,
            coke_start=date(2026, 5, 12),
            coke_day=7,
            full_ru="Врач назначил",
            full_uz="Shifokor tayinladi",
        )
        lines = build_coke_lines(coke, TODAY)
        assert lines[0].full_ru == "Врач назначил"
        assert lines[0].full_uz == "Shifokor tayinladi"

    def test_active_no_coke_start_returns_empty(self) -> None:
        coke = CokeState(kind=CokeKind.ACTIVE, coke_start=None)
        assert build_coke_lines(coke, TODAY) == []

    def test_finished_full_course(self) -> None:
        coke = CokeState(
            kind=CokeKind.FINISHED,
            coke_start=date(2026, 4, 27),
            closed_at=date(2026, 5, 17),
        )
        lines = build_coke_lines(coke, TODAY)
        assert len(lines) == 1
        assert "🟢 💊" in lines[0].text
        assert "21/21" in lines[0].text
        assert lines[0].sort_date == date(2026, 5, 17)

    def test_finished_early(self) -> None:
        coke = CokeState(
            kind=CokeKind.FINISHED,
            coke_start=date(2026, 4, 25),
            closed_at=date(2026, 5, 11),
        )
        lines = build_coke_lines(coke, TODAY)
        assert "17/21" in lines[0].text
        assert "🟢 💊" in lines[0].text

    def test_finished_capped_at_total(self) -> None:
        coke = CokeState(
            kind=CokeKind.FINISHED,
            coke_start=date(2026, 4, 2),
            closed_at=date(2026, 4, 30),
        )
        lines = build_coke_lines(coke, TODAY)
        assert "21/21" in lines[0].text

    def test_finished_with_extension(self) -> None:
        coke = CokeState(
            kind=CokeKind.FINISHED,
            coke_start=date(2026, 5, 14),
            closed_at=date(2026, 6, 20),
            extension_count=1,
        )
        lines = build_coke_lines(coke, TODAY)
        assert "38/42" in lines[0].text

    def test_finished_extended_capped_at_total(self) -> None:
        coke = CokeState(
            kind=CokeKind.FINISHED,
            coke_start=date(2026, 4, 1),
            closed_at=date(2026, 6, 15),
            extension_count=1,
        )
        lines = build_coke_lines(coke, TODAY)
        assert "42/42" in lines[0].text

    def test_finished_no_coke_start_uses_total(self) -> None:
        coke = CokeState(
            kind=CokeKind.FINISHED,
            coke_start=None,
            closed_at=date(2026, 5, 17),
        )
        lines = build_coke_lines(coke, TODAY)
        assert "21/21" in lines[0].text

    def test_finished_end_before_start_clamps_to_zero(self) -> None:
        """S55: max(0, ...) prevents negative counter when end < start."""
        coke = CokeState(
            kind=CokeKind.FINISHED,
            coke_start=date(2026, 5, 10),
            closed_at=date(2026, 5, 8),
        )
        lines = build_coke_lines(coke, TODAY)
        assert "0/21" in lines[0].text

    def test_finished_with_accordion(self) -> None:
        coke = CokeState(
            kind=CokeKind.FINISHED,
            coke_start=date(2026, 4, 27),
            closed_at=date(2026, 5, 17),
            full_ru="Врач назначил второй курс",
            full_uz="Ikkinchi kurs tayinlandi",
        )
        lines = build_coke_lines(coke, TODAY)
        assert lines[0].full_ru == "Врач назначил второй курс"
        assert lines[0].full_uz == "Ikkinchi kurs tayinlandi"

    def test_finished_no_closed_at_returns_empty(self) -> None:
        coke = CokeState(kind=CokeKind.FINISHED, closed_at=None)
        assert build_coke_lines(coke, TODAY) == []

    def test_stopped_with_counter(self) -> None:
        coke = CokeState(
            kind=CokeKind.STOPPED,
            closed_at=date(2026, 5, 5),
            coke_total_days=16,
        )
        lines = build_coke_lines(coke, TODAY)
        assert len(lines) == 1
        assert "❌ 💊" in lines[0].text
        assert "16/21" in lines[0].text
        assert lines[0].sort_date == date(2026, 5, 5)

    def test_stopped_with_extension(self) -> None:
        coke = CokeState(
            kind=CokeKind.STOPPED,
            closed_at=date(2026, 6, 10),
            coke_total_days=27,
            extension_count=1,
        )
        lines = build_coke_lines(coke, TODAY)
        assert "27/42" in lines[0].text

    def test_stopped_zero_total_days_shows_counter(self) -> None:
        """S55: counter always shown for STOPPED coke, even when coke_total_days=0."""
        coke = CokeState(
            kind=CokeKind.STOPPED,
            closed_at=date(2026, 5, 5),
            coke_total_days=0,
        )
        lines = build_coke_lines(coke, TODAY)
        assert lines[0].text == "❌ 💊 5 мая 0/21"

    def test_stopped_with_accordion(self) -> None:
        coke = CokeState(
            kind=CokeKind.STOPPED,
            closed_at=date(2026, 5, 5),
            coke_total_days=16,
            full_ru="Побочные эффекты",
            full_uz="Yon ta'siri",
        )
        lines = build_coke_lines(coke, TODAY)
        assert lines[0].full_ru == "Побочные эффекты"
        assert lines[0].full_uz == "Yon ta'siri"

    def test_stopped_no_closed_at_returns_empty(self) -> None:
        coke = CokeState(kind=CokeKind.STOPPED, closed_at=None)
        assert build_coke_lines(coke, TODAY) == []

    def test_stopped_by_dif_renders_green_with_reason(self) -> None:
        coke = CokeState(
            kind=CokeKind.STOPPED,
            coke_start=date(2026, 5, 1),
            closed_at=date(2026, 5, 10),
            coke_total_days=10,
            closed_auto_trigger="dif_injected",
        )
        lines = build_coke_lines(coke, TODAY)
        assert lines[0].text.startswith("🟢 💊")
        assert lines[0].full_ru == "**Причина закрытия:** был укол ДИФ"

    def test_stopped_manually_renders_red_with_own_text(self) -> None:
        coke = CokeState(
            kind=CokeKind.STOPPED,
            coke_start=date(2026, 5, 1),
            closed_at=date(2026, 5, 10),
            coke_total_days=10,
            closed_auto_trigger=None,
            full_ru="Перестала пить",
            full_uz="Toxtatdi",
        )
        lines = build_coke_lines(coke, TODAY)
        assert lines[0].text.startswith("❌ 💊")
        assert lines[0].full_ru == "Перестала пить"

    def test_stopped_by_legacy_flight_renders_red_not_green(self) -> None:
        # Pre-phase prod events carry auto_trigger="flown" (flight used to
        # auto-stop the coke). After this phase only "dif_injected" is a green
        # success-stop; every other trigger — including the legacy "flown" — must
        # fall through to ❌. Guards against broadening the green branch.
        coke = CokeState(
            kind=CokeKind.STOPPED,
            coke_start=date(2026, 5, 1),
            closed_at=date(2026, 5, 10),
            coke_total_days=10,
            closed_auto_trigger="flown",
            full_ru="Улетела",
            full_uz="Uchib ketdi",
        )
        lines = build_coke_lines(coke, TODAY)
        assert lines[0].text.startswith("❌ 💊")
        assert lines[0].full_ru == "Улетела"

    def test_uz_locale(self) -> None:
        _lang_var.set("uz")
        try:
            coke = CokeState(
                kind=CokeKind.FINISHED,
                coke_start=date(2026, 4, 27),
                closed_at=date(2026, 5, 17),
            )
            lines = build_coke_lines(coke, TODAY)
            assert "💊" in lines[0].text
            assert "17 may" in lines[0].text
        finally:
            _lang_var.set("ru")


class TestAll16Combinations:
    """All Period x Coke combinations from the design doc.

    Screens 1-16 + 15a. Combinations 6-8 and 14-16 were BUGS before S35.
    """

    def test_1_empty_empty(self) -> None:
        lines = build_track_a_lines(PeriodState(), CokeState(), TODAY)
        assert lines == []

    def test_2_waiting_empty(self) -> None:
        lines = build_track_a_lines(
            PeriodState(kind=PeriodKind.WAITING, expected=date(2026, 5, 20)),
            CokeState(),
            TODAY,
        )
        assert len(lines) == 1
        assert "🌙" in lines[0].text

    def test_3_waiting_finished(self) -> None:
        lines = build_track_a_lines(
            PeriodState(kind=PeriodKind.WAITING, expected=date(2026, 5, 20)),
            CokeState(
                kind=CokeKind.FINISHED,
                coke_start=date(2026, 4, 20),
                closed_at=date(2026, 5, 10),
            ),
            TODAY,
        )
        assert len(lines) == 2
        assert "🌙" in lines[0].text
        assert "🟢 💊" in lines[1].text
        assert "21/21" in lines[1].text

    def test_4_waiting_stopped(self) -> None:
        lines = build_track_a_lines(
            PeriodState(kind=PeriodKind.WAITING, expected=date(2026, 5, 20)),
            CokeState(
                kind=CokeKind.STOPPED,
                closed_at=date(2026, 5, 5),
                coke_total_days=16,
            ),
            TODAY,
        )
        assert len(lines) == 2
        assert "🌙" in lines[0].text
        assert "❌ 💊" in lines[1].text
        assert "16/21" in lines[1].text

    def test_5_started_empty(self) -> None:
        lines = build_track_a_lines(
            PeriodState(kind=PeriodKind.STARTED, period_date=date(2026, 5, 10)),
            CokeState(),
            TODAY,
        )
        assert len(lines) == 1
        assert "🟢 🌙" in lines[0].text

    def test_6_started_active(self) -> None:
        lines = build_track_a_lines(
            PeriodState(kind=PeriodKind.STARTED, period_date=date(2026, 5, 10)),
            CokeState(kind=CokeKind.ACTIVE, coke_start=date(2026, 5, 12), coke_day=7),
            TODAY,
        )
        assert len(lines) == 2
        assert "🟢 🌙" in lines[0].text
        assert "💊" in lines[1].text
        assert "7/21" in lines[1].text

    def test_7_started_finished(self) -> None:
        lines = build_track_a_lines(
            PeriodState(kind=PeriodKind.STARTED, period_date=date(2026, 4, 25)),
            CokeState(
                kind=CokeKind.FINISHED,
                coke_start=date(2026, 4, 27),
                closed_at=date(2026, 5, 17),
            ),
            TODAY,
        )
        assert len(lines) == 2
        assert "🟢 🌙" in lines[0].text
        assert "🟢 💊" in lines[1].text

    def test_8_started_stopped(self) -> None:
        lines = build_track_a_lines(
            PeriodState(kind=PeriodKind.STARTED, period_date=date(2026, 4, 25)),
            CokeState(
                kind=CokeKind.STOPPED,
                closed_at=date(2026, 5, 12),
                coke_total_days=16,
            ),
            TODAY,
        )
        assert len(lines) == 2
        assert "🟢 🌙" in lines[0].text
        assert "❌ 💊" in lines[1].text

    def test_9_cancelled_empty(self) -> None:
        lines = build_track_a_lines(
            PeriodState(kind=PeriodKind.CANCELLED, closed_at=date(2026, 5, 16)),
            CokeState(),
            TODAY,
        )
        assert len(lines) == 1
        assert "❌ 🌙" in lines[0].text

    def test_10_cancelled_finished(self) -> None:
        lines = build_track_a_lines(
            PeriodState(kind=PeriodKind.CANCELLED, closed_at=date(2026, 5, 16)),
            CokeState(
                kind=CokeKind.FINISHED,
                coke_start=date(2026, 4, 27),
                closed_at=date(2026, 5, 17),
            ),
            TODAY,
        )
        assert len(lines) == 2
        assert "❌ 🌙" in lines[0].text
        assert "🟢 💊" in lines[1].text

    def test_11_cancelled_stopped(self) -> None:
        lines = build_track_a_lines(
            PeriodState(kind=PeriodKind.CANCELLED, closed_at=date(2026, 5, 16)),
            CokeState(
                kind=CokeKind.STOPPED,
                closed_at=date(2026, 5, 12),
                coke_total_days=16,
            ),
            TODAY,
        )
        assert len(lines) == 2
        assert "❌ 🌙" in lines[0].text
        assert "❌ 💊" in lines[1].text

    def test_12_empty_active_new_s35(self) -> None:
        lines = build_track_a_lines(
            PeriodState(),
            CokeState(kind=CokeKind.ACTIVE, coke_start=date(2026, 5, 12), coke_day=7),
            TODAY,
        )
        assert len(lines) == 1
        assert "💊" in lines[0].text
        assert "7/21" in lines[0].text

    def test_13_empty_finished_new_s35(self) -> None:
        lines = build_track_a_lines(
            PeriodState(),
            CokeState(
                kind=CokeKind.FINISHED,
                coke_start=date(2026, 4, 20),
                closed_at=date(2026, 5, 10),
            ),
            TODAY,
        )
        assert len(lines) == 1
        assert "🟢 💊" in lines[0].text

    def test_14_empty_stopped_new_s35(self) -> None:
        lines = build_track_a_lines(
            PeriodState(),
            CokeState(
                kind=CokeKind.STOPPED,
                closed_at=date(2026, 5, 5),
                coke_total_days=16,
            ),
            TODAY,
        )
        assert len(lines) == 1
        assert "❌ 💊" in lines[0].text

    def test_15_waiting_active_new_s35(self) -> None:
        lines = build_track_a_lines(
            PeriodState(kind=PeriodKind.WAITING, expected=date(2026, 5, 20)),
            CokeState(kind=CokeKind.ACTIVE, coke_start=date(2026, 5, 12), coke_day=7),
            TODAY,
        )
        assert len(lines) == 2
        assert "🌙" in lines[0].text
        assert "💊" in lines[1].text

    def test_15a_waiting_active_both_overdue(self) -> None:
        lines = build_track_a_lines(
            PeriodState(kind=PeriodKind.WAITING, expected=date(2026, 5, 10)),
            CokeState(kind=CokeKind.ACTIVE, coke_start=date(2026, 4, 20), coke_day=29),
            TODAY,
        )
        assert len(lines) == 2
        assert lines[0].text.startswith("🟠")
        assert lines[1].text.startswith("🟠")

    def test_16_cancelled_active_new_s35(self) -> None:
        lines = build_track_a_lines(
            PeriodState(kind=PeriodKind.CANCELLED, closed_at=date(2026, 5, 16)),
            CokeState(kind=CokeKind.ACTIVE, coke_start=date(2026, 5, 12), coke_day=7),
            TODAY,
        )
        assert len(lines) == 2
        assert "❌ 🌙" in lines[0].text
        assert "💊" in lines[1].text


class TestWrapperProperty:
    """Hypothesis: wrapper == period_lines + coke_lines for any valid state."""

    @pytest.mark.parametrize(
        "period",
        [
            PeriodState(),
            PeriodState(kind=PeriodKind.WAITING, expected=date(2026, 5, 20)),
            PeriodState(kind=PeriodKind.STARTED, period_date=date(2026, 5, 10)),
            PeriodState(kind=PeriodKind.CANCELLED, closed_at=date(2026, 5, 16)),
        ],
    )
    @pytest.mark.parametrize(
        "coke",
        [
            CokeState(),
            CokeState(kind=CokeKind.ACTIVE, coke_start=date(2026, 5, 12), coke_day=7),
            CokeState(
                kind=CokeKind.FINISHED,
                coke_start=date(2026, 4, 27),
                closed_at=date(2026, 5, 17),
            ),
            CokeState(
                kind=CokeKind.STOPPED,
                closed_at=date(2026, 5, 5),
                coke_total_days=16,
            ),
        ],
    )
    def test_wrapper_equals_independent_concat(
        self, period: PeriodState, coke: CokeState
    ) -> None:
        wrapper = build_track_a_lines(period, coke, TODAY)
        independent = build_period_lines(period, TODAY) + build_coke_lines(coke, TODAY)
        assert wrapper == independent


class TestCokeSortDate:
    def test_coke_sort_date_uses_end_day_not_start(self) -> None:
        coke = CokeState(kind=CokeKind.ACTIVE, coke_start=date(2026, 5, 1), coke_day=10)
        line = build_coke_track_line(coke, date(2026, 5, 11))
        assert line is not None
        expected_end_day = date(2026, 5, 21)
        assert line.sort_date == expected_end_day
