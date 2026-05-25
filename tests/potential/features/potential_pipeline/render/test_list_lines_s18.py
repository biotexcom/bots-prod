"""S18a — all track list-lines use absolute dates, correct icons per §2.6."""

from __future__ import annotations

from collections.abc import Generator
from datetime import date

import pytest

from libs.i18n import _lang_var
from potential.features.potential_pipeline.render.track_a_list_line import (
    build_track_a_list_line,
)
from potential.features.potential_pipeline.render.track_b_list_line import (
    build_track_b_list_line,
)
from potential.features.potential_pipeline.render.track_c_list_line import (
    build_track_c_list_line,
)
from potential.features.potential_pipeline.render.track_d_list_line import (
    build_track_d_list_line,
)
from potential.models.enums import TrackStateKind
from potential.models.period_enums import CokeKind, PeriodKind
from potential.models.track_state import (
    AnalysisTrackState,
    CokeState,
    DifTrackState,
    OtherTrackState,
    PeriodState,
)

TODAY = date(2026, 5, 6)


@pytest.fixture(autouse=True)
def _reset_lang() -> Generator[None]:
    token = _lang_var.set("ru")
    yield
    _lang_var.reset(token)


# --- Track A ---


def test_track_a_waiting_period() -> None:
    period = PeriodState(kind=PeriodKind.WAITING, expected=date(2026, 5, 12))
    result = build_track_a_list_line(period, CokeState(), TODAY)
    assert result is not None
    assert result.text == "🌙 12 мая через 6 дн."


def test_track_a_coke_active() -> None:
    period = PeriodState(kind=PeriodKind.STARTED)
    coke = CokeState(kind=CokeKind.ACTIVE, coke_start=date(2026, 4, 16), coke_day=10)
    result = build_track_a_list_line(period, coke, TODAY)
    assert result is not None
    assert result.text == "💊 6 мая 10/21"


def test_track_a_waiting_period_future_5d() -> None:
    period = PeriodState(kind=PeriodKind.WAITING, expected=date(2026, 5, 11))
    result = build_track_a_list_line(period, CokeState(), TODAY)
    assert result is not None
    assert result.text == "🌙 11 мая через 5 дн."


def test_track_a_waiting_period_today() -> None:
    period = PeriodState(kind=PeriodKind.WAITING, expected=TODAY)
    result = build_track_a_list_line(period, CokeState(), TODAY)
    assert result is not None
    assert result.text == "🌙 сегодня"


def test_track_a_waiting_period_overdue() -> None:
    period = PeriodState(kind=PeriodKind.WAITING, expected=date(2026, 5, 4))
    result = build_track_a_list_line(period, CokeState(), TODAY)
    assert result is not None
    assert result.text == "🌙 4 мая ⚠️ 2 дн. назад"


def test_track_a_waiting_period_uz_future() -> None:
    token = _lang_var.set("uz")
    try:
        period = PeriodState(kind=PeriodKind.WAITING, expected=date(2026, 5, 11))
        result = build_track_a_list_line(period, CokeState(), TODAY)
        assert result is not None
        assert result.text == "🌙 11 may 5 k. keyin"
    finally:
        _lang_var.reset(token)


def test_track_a_waiting_period_uz_today() -> None:
    token = _lang_var.set("uz")
    try:
        period = PeriodState(kind=PeriodKind.WAITING, expected=TODAY)
        result = build_track_a_list_line(period, CokeState(), TODAY)
        assert result is not None
        assert result.text == "🌙 bugun"
    finally:
        _lang_var.reset(token)


def test_track_a_coke_active_day5() -> None:
    period = PeriodState(kind=PeriodKind.STARTED)
    coke = CokeState(kind=CokeKind.ACTIVE, coke_start=date(2026, 5, 2), coke_day=5)
    result = build_track_a_list_line(period, coke, TODAY)
    assert result is not None
    assert result.text == "💊 22 мая 5/21"


def test_track_a_coke_active_day21() -> None:
    period = PeriodState(kind=PeriodKind.STARTED)
    coke = CokeState(kind=CokeKind.ACTIVE, coke_start=date(2026, 4, 16), coke_day=21)
    result = build_track_a_list_line(period, coke, TODAY)
    assert result is not None
    assert result.text == "💊 6 мая 21/21"


def test_track_a_coke_overdue() -> None:
    period = PeriodState(kind=PeriodKind.STARTED)
    coke = CokeState(kind=CokeKind.ACTIVE, coke_start=date(2026, 4, 12), coke_day=25)
    result = build_track_a_list_line(period, coke, TODAY)
    assert result is not None
    assert result.text == "💊 2 мая 21/21 ⚠️ 4 дн. назад"


def test_track_a_coke_uz_overdue() -> None:
    token = _lang_var.set("uz")
    try:
        period = PeriodState(kind=PeriodKind.STARTED)
        coke = CokeState(
            kind=CokeKind.ACTIVE, coke_start=date(2026, 4, 12), coke_day=25
        )
        result = build_track_a_list_line(period, coke, TODAY)
        assert result is not None
        assert result.text == "💊 2 may 21/21 ⚠️ 4 k. oldin"
    finally:
        _lang_var.reset(token)


def test_track_a_empty_returns_none() -> None:
    assert build_track_a_list_line(PeriodState(), CokeState(), TODAY) is None


def test_track_a_closed_returns_none() -> None:
    period = PeriodState(kind=PeriodKind.STARTED)
    coke = CokeState(kind=CokeKind.FINISHED)
    assert build_track_a_list_line(period, coke, TODAY) is None


# --- Track B ---


def test_track_b_analysis_active_appointment() -> None:
    state = AnalysisTrackState(
        kind=TrackStateKind.ANALYSIS_ACTIVE,
        appointment_date=date(2026, 5, 14),
    )
    result = build_track_b_list_line(state, TODAY)
    assert result is not None
    assert result.text == "🧪 14 мая через 8 дн."


def test_track_b_analysis_active_doctor_1st_waiting() -> None:
    state = AnalysisTrackState(
        kind=TrackStateKind.ANALYSIS_ACTIVE,
        substage="doctor_1st_waiting",
        submitted_at=date(2026, 5, 1),
        result_date=date(2026, 5, 18),
        doctor_1st_date=date(2026, 5, 18),
        days_since_submit=5,
    )
    result = build_track_b_list_line(state, TODAY)
    assert result is not None
    assert result.text == "🥼 18 мая через 12 дн."


def test_track_b_treatment_active() -> None:
    state = AnalysisTrackState(
        kind=TrackStateKind.TREATMENT_ACTIVE,
        treatment_end_date=date(2026, 5, 30),
    )
    result = build_track_b_list_line(state, TODAY)
    assert result is not None
    assert result.text == "🤒 30 мая через 24 дн."


def test_track_b_waiting_donor_verdict() -> None:
    state = AnalysisTrackState(
        kind=TrackStateKind.WAITING_DONOR_VERDICT,
        substage="donor_2nd_waiting",
        donor_verdict_at=date(2026, 5, 22),
    )
    result = build_track_b_list_line(state, TODAY)
    assert result is not None
    assert result.text == "🥼🥼 22 мая через 16 дн."


def test_track_b_analysis_today() -> None:
    state = AnalysisTrackState(
        kind=TrackStateKind.ANALYSIS_ACTIVE,
        appointment_date=TODAY,
    )
    result = build_track_b_list_line(state, TODAY)
    assert result is not None
    assert result.text == "🧪 сегодня"


def test_track_b_treatment_overdue() -> None:
    state = AnalysisTrackState(
        kind=TrackStateKind.TREATMENT_ACTIVE,
        treatment_end_date=date(2026, 5, 3),
    )
    result = build_track_b_list_line(state, TODAY)
    assert result is not None
    assert result.text == "🤒 3 мая ⚠️ 3 дн. назад"


def test_track_b_empty_returns_none() -> None:
    state = AnalysisTrackState(kind=TrackStateKind.EMPTY)
    assert build_track_b_list_line(state, TODAY) is None


# --- Track C ---


def test_track_c_other_active_with_date() -> None:
    state = OtherTrackState(
        kind=TrackStateKind.OTHER_ACTIVE,
        end_date=date(2026, 5, 15),
    )
    result = build_track_c_list_line(state, TODAY)
    assert result is not None
    assert result.text == "🔖 15 мая через 9 дн."


def test_track_c_other_active_today() -> None:
    state = OtherTrackState(
        kind=TrackStateKind.OTHER_ACTIVE,
        end_date=TODAY,
    )
    result = build_track_c_list_line(state, TODAY)
    assert result is not None
    assert result.text == "🔖 сегодня"


def test_track_c_other_active_overdue() -> None:
    state = OtherTrackState(
        kind=TrackStateKind.OTHER_ACTIVE,
        end_date=date(2026, 5, 1),
    )
    result = build_track_c_list_line(state, TODAY)
    assert result is not None
    assert result.text == "🔖 1 мая ⚠️ 5 дн. назад"


def test_track_c_other_active_no_date() -> None:
    state = OtherTrackState(kind=TrackStateKind.OTHER_ACTIVE)
    result = build_track_c_list_line(state, TODAY)
    assert result is not None
    assert result.text == "🔖"


def test_track_c_icon_is_bookmark_not_thought_bubble() -> None:
    state = OtherTrackState(
        kind=TrackStateKind.OTHER_ACTIVE, end_date=date(2026, 5, 15)
    )
    result = build_track_c_list_line(state, TODAY)
    assert result is not None
    assert "🔖" in result.text
    assert "💭" not in result.text


def test_track_c_no_short_text_in_line() -> None:
    state = OtherTrackState(
        kind=TrackStateKind.OTHER_ACTIVE,
        description_ru="ГВ",
        description_uz="GV",
        end_date=date(2026, 5, 15),
    )
    result = build_track_c_list_line(state, TODAY)
    assert result is not None
    assert "ГВ" not in result.text
    assert result.text == "🔖 15 мая через 9 дн."


# --- Track D ---


def test_track_d_dif_rescheduled() -> None:
    state = DifTrackState(dif_phase="rescheduled", dif_date=date(2026, 5, 28))
    result = build_track_d_list_line(state, TODAY)
    assert result is not None
    assert result.text == "💉 28 мая через 22 дн."


def test_track_d_flight_rescheduled() -> None:
    state = DifTrackState(
        dif_phase="injected",
        dif_date=date(2026, 5, 1),
        flight_phase="rescheduled",
        flight_date=date(2026, 6, 5),
    )
    result = build_track_d_list_line(state, TODAY)
    assert result is not None
    assert result.text == "✈️ 5 июн. через 30 дн."


def test_track_d_dif_rescheduled_overdue() -> None:
    state = DifTrackState(dif_phase="rescheduled", dif_date=date(2026, 5, 3))
    result = build_track_d_list_line(state, TODAY)
    assert result is not None
    assert result.text == "💉 3 мая ⚠️ 3 дн. назад"


def test_track_d_dif_rescheduled_today() -> None:
    state = DifTrackState(dif_phase="rescheduled", dif_date=TODAY)
    result = build_track_d_list_line(state, TODAY)
    assert result is not None
    assert result.text == "💉 сегодня"


def test_track_d_dif_injected_returns_none() -> None:
    state = DifTrackState(dif_phase="injected", dif_date=date(2026, 5, 1))
    assert build_track_d_list_line(state, TODAY) is None


def test_track_d_dif_skipped_returns_none() -> None:
    state = DifTrackState(dif_phase="skipped", dif_date=date(2026, 5, 1))
    assert build_track_d_list_line(state, TODAY) is None


def test_track_d_empty_returns_none() -> None:
    state = DifTrackState()
    assert build_track_d_list_line(state, TODAY) is None


# --- UZ language ---


def test_track_a_uz_absolute_date() -> None:
    token = _lang_var.set("uz")
    try:
        period = PeriodState(kind=PeriodKind.WAITING, expected=date(2026, 5, 12))
        result = build_track_a_list_line(period, CokeState(), TODAY)
        assert result is not None
        assert result.text == "🌙 12 may 6 k. keyin"
    finally:
        _lang_var.reset(token)


def test_track_b_uz_absolute_date() -> None:
    token = _lang_var.set("uz")
    try:
        state = AnalysisTrackState(
            kind=TrackStateKind.ANALYSIS_ACTIVE,
            appointment_date=date(2026, 5, 14),
        )
        result = build_track_b_list_line(state, TODAY)
        assert result is not None
        assert result.text == "🧪 14 may 8 k. keyin"
    finally:
        _lang_var.reset(token)
