from __future__ import annotations

from datetime import date

from libs.i18n import _lang_var
from potential.features.potential_pipeline.render.track_a_line import (
    build_coke_lines,
    build_coke_track_line,
    build_period_lines,
    build_track_a_lines,
)
from potential.models.period_enums import CokeKind, PeriodKind
from potential.models.track_state import CokeState, PeriodState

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
