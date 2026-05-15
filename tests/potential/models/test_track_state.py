"""Frozen-dataclass invariants for PeriodTrackState (S4) + AnalysisTrackState (S5)."""

from __future__ import annotations

import dataclasses
from datetime import date

import pytest

from potential.models.enums import TrackStateKind
from potential.models.period_enums import PeriodKind
from potential.models.track_state import (
    AnalysisTrackState,
    DifTrackState,
    PeriodTrackState,
)


def test_default_state_is_empty() -> None:
    s = PeriodTrackState()
    assert s.period_kind == PeriodKind.EMPTY
    assert s.expected is None
    assert s.overdue_days == 0
    assert s.extension_count == 0
    assert s.waiting_event_id is None
    assert s.coke_start is None
    assert s.coke_day == 0
    assert s.coke_event_id is None
    assert s.closed_at is None
    assert s.closed_reason_code is None
    assert s.coke_total_days == 0
    assert s.closed_reason_ru == ""
    assert s.closed_reason_uz == ""


def test_waiting_period_state() -> None:
    s = PeriodTrackState(
        period_kind=PeriodKind.WAITING,
        expected=date(2026, 4, 25),
        overdue_days=0,
        extension_count=2,
        waiting_event_id=7,
    )
    assert s.expected == date(2026, 4, 25)
    assert s.extension_count == 2


def test_state_is_frozen() -> None:
    s = PeriodTrackState()
    with pytest.raises((AttributeError, TypeError)):
        s.period_kind = PeriodKind.WAITING  # type: ignore[misc]


# Phase S5 -- AnalysisTrackState invariants


def test_analysis_state_default_is_empty() -> None:
    state = AnalysisTrackState(kind=TrackStateKind.EMPTY)
    assert state.kind == TrackStateKind.EMPTY
    assert state.appointment_date is None
    assert state.appointment_event_id is None
    assert state.is_retake is False
    assert state.overdue_days == 0
    assert state.extension_count == 0
    assert state.submitted_at is None
    assert state.submitted_event_id is None
    assert state.days_since_submit == 0
    assert state.verdict is None
    assert state.treatment_description_ru == ""
    assert state.treatment_description_uz == ""
    assert state.treatment_end_date is None
    assert state.treatment_event_id is None
    assert state.treatment_extension_count == 0
    assert state.closed_at is None
    assert state.closed_reason_code is None
    assert state.closed_reason_ru == ""
    assert state.closed_reason_uz == ""


def test_analysis_state_is_frozen() -> None:
    state = AnalysisTrackState(kind=TrackStateKind.EMPTY)
    with pytest.raises(dataclasses.FrozenInstanceError):
        state.kind = TrackStateKind.ANALYSIS_ACTIVE  # type: ignore[misc]


def test_analysis_state_carries_treatment_fields() -> None:
    state = AnalysisTrackState(
        kind=TrackStateKind.TREATMENT_ACTIVE,
        treatment_end_date=date(2026, 5, 2),
        treatment_description_ru="бесплодие",
        treatment_description_uz="bepushtlik",
        treatment_event_id=42,
        treatment_extension_count=1,
    )
    assert state.kind is TrackStateKind.TREATMENT_ACTIVE
    assert state.treatment_end_date == date(2026, 5, 2)
    assert state.treatment_extension_count == 1
    assert state.treatment_description_ru == "бесплодие"
    assert state.treatment_description_uz == "bepushtlik"
    assert state.treatment_event_id == 42


def test_analysis_state_carries_appointment_fields() -> None:
    state = AnalysisTrackState(
        kind=TrackStateKind.ANALYSIS_ACTIVE,
        appointment_date=date(2026, 4, 22),
        appointment_event_id=10,
        is_retake=True,
        extension_count=2,
    )
    assert state.appointment_date == date(2026, 4, 22)
    assert state.appointment_event_id == 10
    assert state.is_retake is True
    assert state.extension_count == 2


# Phase S16a -- DifTrackState invariants


def test_dif_track_state_defaults() -> None:
    state = DifTrackState()
    assert state.dif_phase is None
    assert state.flight_phase is None
    assert state.dif_date is None
    assert state.flight_date is None
    assert state.dif_short_ru == ""
    assert state.dif_short_uz == ""
    assert state.dif_full_ru == ""
    assert state.dif_full_uz == ""
    assert state.flight_short_ru == ""
    assert state.flight_short_uz == ""
    assert state.flight_full_ru == ""
    assert state.flight_full_uz == ""


def test_dif_track_state_frozen() -> None:
    state = DifTrackState(dif_phase="injected", dif_date=date(2026, 5, 6))
    with pytest.raises(dataclasses.FrozenInstanceError):
        state.dif_phase = "skipped"  # type: ignore[misc]


def test_dif_track_state_with_both_phases() -> None:
    state = DifTrackState(
        dif_phase="injected",
        dif_date=date(2026, 5, 1),
        flight_phase="rescheduled",
        flight_date=date(2026, 5, 15),
        flight_short_ru="ждём билеты",
        flight_short_uz="chipta kutamiz",
    )
    assert state.dif_phase == "injected"
    assert state.flight_phase == "rescheduled"
    assert state.flight_short_ru == "ждём билеты"
