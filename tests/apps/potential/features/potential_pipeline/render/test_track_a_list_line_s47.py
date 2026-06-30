"""S47 — track_a_list_line returns TrackLine | None (coke first)."""

from __future__ import annotations

from datetime import date, timedelta

from apps.potential.features.potential_pipeline.render.track_a_list_line import (
    build_track_a_list_line,
)
from apps.potential.features.potential_pipeline.render.track_line import TrackLine
from apps.potential.models.period_enums import CokeKind, PeriodKind
from apps.potential.models.track_state import CokeState, PeriodState

TODAY = date(2026, 5, 22)


def test_returns_trackline_for_coke() -> None:
    coke = CokeState(
        kind=CokeKind.ACTIVE,
        coke_start=TODAY - timedelta(days=10),
        coke_day=11,
        full_ru="лечение в процессе",
        full_uz="davolanish jarayonda",
    )
    result = build_track_a_list_line(PeriodState(), coke, TODAY)
    assert isinstance(result, TrackLine)
    assert "💊" in result.text
    assert result.full_ru == "лечение в процессе"
    assert result.full_uz == "davolanish jarayonda"


def test_returns_trackline_for_period() -> None:
    period = PeriodState(
        kind=PeriodKind.WAITING,
        expected=TODAY + timedelta(days=5),
        full_ru="ожидание месячных",
        full_uz="hayz kutish",
    )
    result = build_track_a_list_line(period, CokeState(), TODAY)
    assert isinstance(result, TrackLine)
    assert "🌙" in result.text
    assert result.full_ru == "ожидание месячных"


def test_coke_takes_priority_over_period() -> None:
    period = PeriodState(kind=PeriodKind.WAITING, expected=TODAY + timedelta(days=5))
    coke = CokeState(kind=CokeKind.ACTIVE, coke_start=TODAY - timedelta(days=5))
    result = build_track_a_list_line(period, coke, TODAY)
    assert isinstance(result, TrackLine)
    assert "💊" in result.text


def test_returns_none_when_inactive() -> None:
    result = build_track_a_list_line(PeriodState(), CokeState(), TODAY)
    assert result is None
