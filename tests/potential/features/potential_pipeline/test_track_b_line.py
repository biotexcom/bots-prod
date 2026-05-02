"""Track B main-card line renderer (Phase S5).

Snapshot-style coverage of all 14 spec states from main-card.md
"Все состояния трека Б". RU exact match + UZ substring per templates.md §11.
"""

from __future__ import annotations

from datetime import date

import pytest

from libs.i18n import _lang_var
from potential.features.potential_pipeline.render.track_b_line import build_track_b_line
from potential.models.enums import ReasonCode, TrackStateKind
from potential.models.track_state import AnalysisTrackState


@pytest.fixture(autouse=True)
def _reset_lang() -> None:
    _lang_var.set("ru")


# ===== EMPTY =====


def test_empty_state_ru() -> None:
    line = build_track_b_line(AnalysisTrackState())
    assert line == "🧪 Анализы — не назначено"


def test_empty_state_uz() -> None:
    _lang_var.set("uz")
    line = build_track_b_line(AnalysisTrackState())
    assert "tayinlanmagan" in line


# ===== ANALYSIS_ACTIVE: appointed (in-time / overdue) =====


def test_analyses_appointed_in_time_ru() -> None:
    state = AnalysisTrackState(
        kind=TrackStateKind.ANALYSIS_ACTIVE,
        appointment_date=date(2026, 4, 22),
        appointment_event_id=7,
        is_retake=False,
        overdue_days=0,
    )
    line = build_track_b_line(state)
    assert line == "🧪 Придёт на анализы 22.04.2026"


def test_analyses_appointed_overdue_ru() -> None:
    state = AnalysisTrackState(
        kind=TrackStateKind.ANALYSIS_ACTIVE,
        appointment_date=date(2026, 4, 22),
        appointment_event_id=7,
        is_retake=False,
        overdue_days=5,
    )
    line = build_track_b_line(state)
    assert "Должна была прийти 22.04.2026" in line


def test_retake_appointed_in_time_ru() -> None:
    state = AnalysisTrackState(
        kind=TrackStateKind.ANALYSIS_ACTIVE,
        appointment_date=date(2026, 5, 5),
        appointment_event_id=7,
        is_retake=True,
    )
    line = build_track_b_line(state)
    assert "пересдачу 05.05.2026" in line


def test_retake_appointed_overdue_ru() -> None:
    state = AnalysisTrackState(
        kind=TrackStateKind.ANALYSIS_ACTIVE,
        appointment_date=date(2026, 5, 5),
        appointment_event_id=7,
        is_retake=True,
        overdue_days=2,
    )
    line = build_track_b_line(state)
    assert "Должна была пересдать 05.05.2026" in line


# ===== ANALYSIS_ACTIVE: submitted (in-time / overdue) =====


def test_analyses_submitted_wait_result_ru() -> None:
    state = AnalysisTrackState(
        kind=TrackStateKind.ANALYSIS_ACTIVE,
        submitted_at=date(2026, 4, 18),
        submitted_event_id=8,
        days_since_submit=1,
        is_retake=False,
    )
    line = build_track_b_line(state)
    assert "Сдала анализы 18.04.2026" in line
    assert "ждём результат" in line


def test_analyses_submitted_overdue_ru() -> None:
    state = AnalysisTrackState(
        kind=TrackStateKind.ANALYSIS_ACTIVE,
        submitted_at=date(2026, 4, 18),
        submitted_event_id=8,
        days_since_submit=7,
        is_retake=False,
    )
    line = build_track_b_line(state)
    assert "7 дней без результата" in line


def test_retake_submitted_wait_result_ru() -> None:
    state = AnalysisTrackState(
        kind=TrackStateKind.ANALYSIS_ACTIVE,
        submitted_at=date(2026, 5, 5),
        submitted_event_id=8,
        days_since_submit=1,
        is_retake=True,
    )
    line = build_track_b_line(state)
    assert "Пересдала анализы 05.05.2026" in line


def test_retake_submitted_overdue_ru() -> None:
    state = AnalysisTrackState(
        kind=TrackStateKind.ANALYSIS_ACTIVE,
        submitted_at=date(2026, 5, 5),
        submitted_event_id=8,
        days_since_submit=8,
        is_retake=True,
    )
    line = build_track_b_line(state)
    assert "Пересдала 05.05.2026" in line
    assert "8 дней без результата" in line


# ===== TREATMENT_ACTIVE (in-time / overdue) =====


def test_treatment_in_time_ru() -> None:
    state = AnalysisTrackState(
        kind=TrackStateKind.TREATMENT_ACTIVE,
        treatment_end_date=date(2026, 5, 2),
        treatment_event_id=10,
    )
    line = build_track_b_line(state)
    # S13 §3.1: «short» prefix only when state.short_ru non-empty (legacy events
    # without short_* still render the bare line as before).
    assert line == "🤒 Лечится до 02.05.2026"


def test_treatment_overdue_ru() -> None:
    state = AnalysisTrackState(
        kind=TrackStateKind.TREATMENT_ACTIVE,
        treatment_end_date=date(2026, 5, 2),
        treatment_event_id=10,
        overdue_days=3,
    )
    line = build_track_b_line(state)
    assert "Лечение до 02.05.2026 — срок прошёл" in line


# ===== CLOSED_SUCCESS =====


def test_closed_success_verdict_ok_ru() -> None:
    state = AnalysisTrackState(
        kind=TrackStateKind.CLOSED_SUCCESS,
        submitted_at=date(2026, 4, 18),
        verdict="ok",
        closed_at=date(2026, 4, 21),
    )
    line = build_track_b_line(state)
    assert "Анализы сданы 18.04.2026 — всё ок" in line


# ===== CLOSED_NEGATIVE =====


def test_closed_no_show_ru() -> None:
    state = AnalysisTrackState(
        kind=TrackStateKind.CLOSED_NEGATIVE,
        appointment_date=date(2026, 4, 22),
        closed_reason_code=ReasonCode.NO_SHOW.value,
        closed_reason_ru="не отвечает, связи нет",
        closed_reason_uz="javob bermayapti",
        closed_at=date(2026, 4, 23),
    )
    line = build_track_b_line(state)
    assert "Не пришла на анализы 22.04.2026" in line
    assert "не отвечает, связи нет" in line


def test_closed_no_show_truncates_long_reason() -> None:
    long_reason = "не отвечает уже больше недели и совсем пропала с радаров"
    state = AnalysisTrackState(
        kind=TrackStateKind.CLOSED_NEGATIVE,
        appointment_date=date(2026, 4, 22),
        closed_reason_code=ReasonCode.NO_SHOW.value,
        closed_reason_ru=long_reason,
    )
    line = build_track_b_line(state)
    assert "..." in line
    # Original full reason is NOT in the line.
    assert long_reason not in line


def test_closed_treatment_failed_ru() -> None:
    state = AnalysisTrackState(
        kind=TrackStateKind.CLOSED_NEGATIVE,
        treatment_end_date=date(2026, 5, 2),
        closed_reason_code=ReasonCode.NOT_TREATED.value,
        closed_reason_ru="не пошла в аптеку",
    )
    line = build_track_b_line(state)
    assert "Лечилась до 02.05.2026 (не прошла)" in line
    assert "не пошла в аптеку" in line


def test_closed_doctor_reject_fallback_ru() -> None:
    """Mode 3 normally takes over via compute_card_mode; this is the fallback."""
    state = AnalysisTrackState(
        kind=TrackStateKind.CLOSED_NEGATIVE,
        closed_at=date(2026, 4, 21),
        verdict="rejected",
        closed_reason_code=ReasonCode.DOCTOR_REJECT.value,
        closed_reason_ru="бесплодие 2 степени",
    )
    line = build_track_b_line(state)
    assert "Не подходит по анализам 21.04.2026" in line
    assert "бесплодие 2 степени" in line


# ===== UZ branch coverage (substring) =====


def test_uz_appointed_in_time() -> None:
    _lang_var.set("uz")
    state = AnalysisTrackState(
        kind=TrackStateKind.ANALYSIS_ACTIVE,
        appointment_date=date(2026, 4, 22),
        is_retake=False,
    )
    line = build_track_b_line(state)
    assert "Tahlilga keladi 22.04.2026" in line


def test_uz_treatment_in_time() -> None:
    _lang_var.set("uz")
    state = AnalysisTrackState(
        kind=TrackStateKind.TREATMENT_ACTIVE,
        treatment_end_date=date(2026, 5, 2),
    )
    line = build_track_b_line(state)
    assert "Davolanmoqda 02.05.2026 gacha" in line


def test_uz_closed_no_show_uses_uz_reason() -> None:
    _lang_var.set("uz")
    state = AnalysisTrackState(
        kind=TrackStateKind.CLOSED_NEGATIVE,
        appointment_date=date(2026, 4, 22),
        closed_reason_code=ReasonCode.NO_SHOW.value,
        closed_reason_ru="ru text",
        closed_reason_uz="javob bermayapti",
    )
    line = build_track_b_line(state)
    assert "javob bermayapti" in line
    assert "ru text" not in line


# ===== S13 sub-scope A: «short» quote embedding =====


def test_treatment_active_embeds_short_in_quotes_ru() -> None:
    """S13 §3.1 — TREATMENT_ACTIVE renders `«{short_ru}»` next to date."""
    state = AnalysisTrackState(
        kind=TrackStateKind.TREATMENT_ACTIVE,
        short_ru="Хламидиоз",
        short_uz="Xlamidioz",
        full_ru="Антибиотики 14 дней.",
        full_uz="Antibiotik 14 kun.",
        treatment_end_date=date(2026, 6, 14),
    )
    line = build_track_b_line(state)
    assert "«Хламидиоз»" in line
    assert "14.06.2026" in line


def test_treatment_active_omits_quotes_when_short_empty() -> None:
    """No `«»` rendered when `short_*` empty (legacy events)."""
    state = AnalysisTrackState(
        kind=TrackStateKind.TREATMENT_ACTIVE,
        treatment_end_date=date(2026, 5, 2),
    )
    line = build_track_b_line(state)
    assert "«" not in line


def test_treatment_cancel_embeds_short_in_quotes_ru() -> None:
    """S13 §3.1 — closed_negative TREATMENT_CANCEL renders `«»` quote."""
    state = AnalysisTrackState(
        kind=TrackStateKind.CLOSED_NEGATIVE,
        treatment_end_date=date(2026, 5, 2),
        closed_reason_code=ReasonCode.NOT_TREATED.value,
        closed_reason_ru="бросила сама",
        closed_reason_uz="o'zi tashladi",
    )
    line = build_track_b_line(state)
    assert "«бросила сама»" in line


def test_no_show_embeds_short_in_quotes_uz() -> None:
    """S13 §3.1 — closed_negative NO_SHOW renders `«»` quote (UZ branch)."""
    _lang_var.set("uz")
    state = AnalysisTrackState(
        kind=TrackStateKind.CLOSED_NEGATIVE,
        appointment_date=date(2026, 4, 22),
        closed_reason_code=ReasonCode.NO_SHOW.value,
        closed_reason_ru="забыла",
        closed_reason_uz="unutgan",
    )
    line = build_track_b_line(state)
    assert "«unutgan»" in line
