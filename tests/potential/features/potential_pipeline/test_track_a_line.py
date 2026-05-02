"""Snapshot all 8 main-card Track A states bilingual (RU + UZ)."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import date

import pytest

from libs.i18n import _lang_var
from potential.features.potential_pipeline.render.track_a_line import (
    build_track_a_line,
)
from potential.models.enums import ReasonCode, TrackStateKind
from potential.models.track_state import PeriodTrackState


@pytest.fixture
def ru_lang() -> Iterator[None]:
    token = _lang_var.set("ru")
    try:
        yield
    finally:
        _lang_var.reset(token)


@pytest.fixture
def uz_lang() -> Iterator[None]:
    token = _lang_var.set("uz")
    try:
        yield
    finally:
        _lang_var.reset(token)


def test_empty_ru(ru_lang: None) -> None:
    _ = ru_lang
    assert build_track_a_line(PeriodTrackState()) == "⏳ Цикл/Коки — не назначено"


def test_empty_uz(uz_lang: None) -> None:
    _ = uz_lang
    assert "tayinlanmagan" in build_track_a_line(PeriodTrackState())


def test_waiting_in_time_ru(ru_lang: None) -> None:
    _ = ru_lang
    state = PeriodTrackState(
        kind=TrackStateKind.WAITING_PERIOD,
        expected=date(2026, 4, 25),
    )
    assert build_track_a_line(state) == "⏳ Ждём месячные до 25.04.2026"


def test_waiting_overdue_ru(ru_lang: None) -> None:
    _ = ru_lang
    state = PeriodTrackState(
        kind=TrackStateKind.WAITING_PERIOD,
        expected=date(2026, 4, 25),
        overdue_days=3,
    )
    assert "⏳ Задержка 3 дня" in build_track_a_line(state)


def test_coke_day_7_ru(ru_lang: None) -> None:
    _ = ru_lang
    state = PeriodTrackState(
        kind=TrackStateKind.COKE_ACTIVE,
        coke_start=date(2026, 4, 25),
        coke_day=7,
    )
    assert build_track_a_line(state) == "💊 Пьёт коки, день 7 из 21"


def test_coke_day_21_ru(ru_lang: None) -> None:
    _ = ru_lang
    state = PeriodTrackState(
        kind=TrackStateKind.COKE_ACTIVE,
        coke_start=date(2026, 4, 25),
        coke_day=21,
    )
    assert build_track_a_line(state) == "💊 Пьёт коки, день 21 из 21"


def test_coke_overdue_ru(ru_lang: None) -> None:
    _ = ru_lang
    state = PeriodTrackState(
        kind=TrackStateKind.COKE_ACTIVE,
        coke_start=date(2026, 4, 25),
        coke_day=23,
    )
    assert "💊 Курс окончен 15.05.2026" in build_track_a_line(state)


def test_closed_success_full_ru(ru_lang: None) -> None:
    _ = ru_lang
    state = PeriodTrackState(
        kind=TrackStateKind.CLOSED_SUCCESS,
        coke_start=date(2026, 4, 25),
        closed_at=date(2026, 5, 15),
        coke_total_days=21,
        closed_reason_code=ReasonCode.COKE_COURSE_FINISHED.value,
    )
    assert "💊 Пила коки 25.04.2026–15.05.2026 (21 день)" in build_track_a_line(state)


def test_closed_success_partial_ru(ru_lang: None) -> None:
    _ = ru_lang
    state = PeriodTrackState(
        kind=TrackStateKind.CLOSED_SUCCESS,
        coke_start=date(2026, 4, 25),
        closed_at=date(2026, 5, 11),
        coke_total_days=17,
        closed_reason_code=ReasonCode.COKE_COURSE_FINISHED.value,
    )
    assert "(17 дней)" in build_track_a_line(state)


def test_closed_negative_stopped_ru(ru_lang: None) -> None:
    """S13 §3.1: `💊❌ Коки · «{short}»` / `перестала на N день, DD месяц`."""
    _ = ru_lang
    state = PeriodTrackState(
        kind=TrackStateKind.CLOSED_NEGATIVE,
        coke_start=date(2026, 4, 25),
        closed_at=date(2026, 4, 29),
        coke_total_days=5,
        closed_reason_code=ReasonCode.STOPPED_COKE.value,
        closed_reason_ru="побочки, тошнота",
        closed_reason_uz="yon ta'sirlar",
    )
    line = build_track_a_line(state)
    assert "💊❌ Коки" in line
    assert "«побочки, тошнота»" in line
    assert "29 апреля" in line


def test_closed_negative_period_cancelled_ru(ru_lang: None) -> None:
    """S13 §3.1: `⏳❌ Ждали месячные · «{short}»` / `отменили DD месяц`."""
    _ = ru_lang
    state = PeriodTrackState(
        kind=TrackStateKind.CLOSED_NEGATIVE,
        expected=date(2026, 7, 25),
        closed_at=date(2026, 7, 27),
        closed_reason_code=ReasonCode.PERIOD_CANCELLED.value,
        closed_reason_ru="ошибка цикла",
        closed_reason_uz="siklda xato",
    )
    line = build_track_a_line(state)
    assert "⏳❌ Ждали месячные" in line
    assert "«ошибка цикла»" in line
    assert "отменили 27 июля" in line


def test_closed_negative_stopped_uz(uz_lang: None) -> None:
    _ = uz_lang
    state = PeriodTrackState(
        kind=TrackStateKind.CLOSED_NEGATIVE,
        coke_start=date(2026, 4, 25),
        closed_at=date(2026, 4, 29),
        coke_total_days=5,
        closed_reason_code=ReasonCode.STOPPED_COKE.value,
        closed_reason_ru="побочки",
        closed_reason_uz="yon ta'sirlar",
    )
    line = build_track_a_line(state)
    assert "to'xtatgan" in line
    assert "«yon ta'sirlar»" in line


def test_waiting_uz(uz_lang: None) -> None:
    _ = uz_lang
    state = PeriodTrackState(
        kind=TrackStateKind.WAITING_PERIOD,
        expected=date(2026, 4, 25),
    )
    assert "Oylik kutilmoqda" in build_track_a_line(state)


def test_period_cancelled_state_embeds_short_in_quotes_ru(ru_lang: None) -> None:
    """S13 sub-scope A — closed_reason_ru is embedded in `«»` quotes per design §3.1."""
    _ = ru_lang
    state = PeriodTrackState(
        kind=TrackStateKind.CLOSED_NEGATIVE,
        expected=date(2026, 4, 15),
        closed_at=date(2026, 4, 18),
        closed_reason_code=ReasonCode.PERIOD_CANCELLED.value,
        closed_reason_ru="передумала",
        closed_reason_uz="fikrini o'zgartirdi",
        full_ru="...",
        full_uz="...",
    )
    line = build_track_a_line(state)
    assert "«передумала»" in line
    assert "отменили 18 апреля" in line


def test_coke_stopped_state_embeds_short_in_quotes_uz(uz_lang: None) -> None:
    """S13 sub-scope A — closed_reason_uz is embedded in `«»` quotes per design §3.1."""
    _ = uz_lang
    state = PeriodTrackState(
        kind=TrackStateKind.CLOSED_NEGATIVE,
        coke_start=date(2026, 4, 16),
        closed_at=date(2026, 4, 20),
        coke_total_days=5,
        closed_reason_code=ReasonCode.STOPPED_COKE.value,
        closed_reason_ru="побочки",
        closed_reason_uz="yon ta'sir",
        full_ru="...",
        full_uz="...",
    )
    line = build_track_a_line(state)
    assert "«yon ta'sir»" in line
