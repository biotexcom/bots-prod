"""Phase S14 §7.6 + Rule 10 — Track B track-line in Y-format.

Snapshot dispatch on `(kind, substage)` pairs (sur-only — S15 will add donor).
The blockquote `<blockquote expandable>{full_*}</blockquote>` is appended by
the main-card body builder, NOT by `build_track_b_line` itself.
"""

from __future__ import annotations

from collections.abc import Iterator
from datetime import date

import pytest

from libs.i18n import _lang_var
from potential.features.potential_pipeline.render.track_b_line import (
    build_track_b_line,
)
from potential.models.enums import ReasonCode, TrackStateKind
from potential.models.track_state import AnalysisTrackState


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


# ─────────────────────────────────────────────────────────────────────────
# EMPTY → "" (rendered nothing)
# ─────────────────────────────────────────────────────────────────────────


def test_empty_returns_empty_string_ru(ru_lang: None) -> None:
    _ = ru_lang
    assert build_track_b_line(AnalysisTrackState()) == ""


def test_empty_returns_empty_string_uz(uz_lang: None) -> None:
    _ = uz_lang
    assert build_track_b_line(AnalysisTrackState()) == ""


# ─────────────────────────────────────────────────────────────────────────
# ANALYSIS_ACTIVE substage=appointment — same icon/format whether overdue
# ─────────────────────────────────────────────────────────────────────────


def test_appointment_in_time_ru(ru_lang: None) -> None:
    _ = ru_lang
    state = AnalysisTrackState(
        kind=TrackStateKind.ANALYSIS_ACTIVE,
        substage="appointment",
        appointment_date=date(2026, 5, 10),
    )
    assert build_track_b_line(state) == "🧪 <b>Анализы</b> 10 мая"


def test_appointment_overdue_same_format_ru(ru_lang: None) -> None:
    _ = ru_lang
    state = AnalysisTrackState(
        kind=TrackStateKind.ANALYSIS_ACTIVE,
        substage="appointment",
        appointment_date=date(2026, 5, 1),
        overdue_days=4,
    )
    assert build_track_b_line(state) == "🧪 <b>Анализы</b> 1 мая"


def test_appointment_uz(uz_lang: None) -> None:
    _ = uz_lang
    state = AnalysisTrackState(
        kind=TrackStateKind.ANALYSIS_ACTIVE,
        substage="appointment",
        appointment_date=date(2026, 5, 10),
    )
    out = build_track_b_line(state)
    assert "<b>Tahlillar</b>" in out
    assert "10 may" in out


# ─────────────────────────────────────────────────────────────────────────
# ANALYSIS_ACTIVE substage=doctor_1st_waiting — submitted_at as proxy date
# ─────────────────────────────────────────────────────────────────────────


def test_doctor_1st_waiting_ru(ru_lang: None) -> None:
    _ = ru_lang
    state = AnalysisTrackState(
        kind=TrackStateKind.ANALYSIS_ACTIVE,
        substage="doctor_1st_waiting",
        submitted_at=date(2026, 5, 15),
    )
    assert build_track_b_line(state) == "🥼 <b>1-й врач</b> 15 мая"


def test_doctor_1st_waiting_uz(uz_lang: None) -> None:
    _ = uz_lang
    state = AnalysisTrackState(
        kind=TrackStateKind.ANALYSIS_ACTIVE,
        substage="doctor_1st_waiting",
        submitted_at=date(2026, 5, 15),
    )
    out = build_track_b_line(state)
    assert "🥼" in out
    assert "<b>1-shifokor</b>" in out
    assert "15 may" in out


# ─────────────────────────────────────────────────────────────────────────
# TREATMENT_ACTIVE — treatment_end_date + «short» on next line
# ─────────────────────────────────────────────────────────────────────────


def test_treatment_active_with_short_ru(ru_lang: None) -> None:
    _ = ru_lang
    state = AnalysisTrackState(
        kind=TrackStateKind.TREATMENT_ACTIVE,
        treatment_end_date=date(2026, 6, 14),
        short_ru="Хламидиоз",
        short_uz="Xlamidioz",
    )
    assert build_track_b_line(state) == "🤒 <b>Лечение</b> 14 июня\n«Хламидиоз»"


def test_treatment_active_no_short_ru(ru_lang: None) -> None:
    """Legacy events without `short_*` render the bare line (no quote line)."""
    _ = ru_lang
    state = AnalysisTrackState(
        kind=TrackStateKind.TREATMENT_ACTIVE,
        treatment_end_date=date(2026, 6, 14),
    )
    assert build_track_b_line(state) == "🤒 <b>Лечение</b> 14 июня"


def test_treatment_active_uz(uz_lang: None) -> None:
    _ = uz_lang
    state = AnalysisTrackState(
        kind=TrackStateKind.TREATMENT_ACTIVE,
        treatment_end_date=date(2026, 6, 14),
        short_ru="x",
        short_uz="Xlamidioz",
    )
    out = build_track_b_line(state)
    assert "<b>Davolash</b>" in out
    assert "«Xlamidioz»" in out


# ─────────────────────────────────────────────────────────────────────────
# CLOSED_SUCCESS substage=doctor_1st (verdict=ok)
# ─────────────────────────────────────────────────────────────────────────


def test_closed_success_doctor_1st_ok_ru(ru_lang: None) -> None:
    _ = ru_lang
    state = AnalysisTrackState(
        kind=TrackStateKind.CLOSED_SUCCESS,
        substage="doctor_1st",
        closed_at=date(2026, 5, 18),
        verdict="ok",
    )
    assert build_track_b_line(state) == "✅ <b>1-й врач</b> 18 мая"


def test_closed_success_doctor_1st_ok_uz(uz_lang: None) -> None:
    _ = uz_lang
    state = AnalysisTrackState(
        kind=TrackStateKind.CLOSED_SUCCESS,
        substage="doctor_1st",
        closed_at=date(2026, 5, 18),
        verdict="ok",
    )
    out = build_track_b_line(state)
    assert "✅ <b>1-shifokor</b>" in out
    assert "18 may" in out


# ─────────────────────────────────────────────────────────────────────────
# CLOSED_NEGATIVE substage=appointment (no_show)
# ─────────────────────────────────────────────────────────────────────────


def test_closed_negative_no_show_ru_shows_short(ru_lang: None) -> None:
    _ = ru_lang
    state = AnalysisTrackState(
        kind=TrackStateKind.CLOSED_NEGATIVE,
        substage="appointment",
        appointment_date=date(2026, 4, 22),
        closed_reason_code=ReasonCode.NO_SHOW.value,
        closed_reason_ru="Не пришла",
        closed_reason_uz="Kelmadi",
    )
    assert build_track_b_line(state) == "❌ <b>Анализы</b> 22 апреля\n«Не пришла»"


def test_closed_negative_no_show_uz(uz_lang: None) -> None:
    _ = uz_lang
    state = AnalysisTrackState(
        kind=TrackStateKind.CLOSED_NEGATIVE,
        substage="appointment",
        appointment_date=date(2026, 4, 22),
        closed_reason_code=ReasonCode.NO_SHOW.value,
        closed_reason_ru="ru text",
        closed_reason_uz="Kelmadi",
    )
    out = build_track_b_line(state)
    assert "❌ <b>Tahlillar</b>" in out
    assert "«Kelmadi»" in out
    assert "ru text" not in out


# ─────────────────────────────────────────────────────────────────────────
# CLOSED_NEGATIVE substage=doctor_1st (verdict=rejected)
# ─────────────────────────────────────────────────────────────────────────


def test_closed_negative_doctor_1st_rejected_ru(ru_lang: None) -> None:
    _ = ru_lang
    state = AnalysisTrackState(
        kind=TrackStateKind.CLOSED_NEGATIVE,
        substage="doctor_1st",
        closed_at=date(2026, 5, 18),
        verdict="rejected",
        closed_reason_code=ReasonCode.DOCTOR_REJECT.value,
        closed_reason_ru="Бесплодие",
        closed_reason_uz="Bepushtlik",
    )
    assert build_track_b_line(state) == "❌ <b>1-й врач</b> 18 мая\n«Бесплодие»"


def test_closed_negative_doctor_1st_rejected_uz(uz_lang: None) -> None:
    _ = uz_lang
    state = AnalysisTrackState(
        kind=TrackStateKind.CLOSED_NEGATIVE,
        substage="doctor_1st",
        closed_at=date(2026, 5, 18),
        verdict="rejected",
        closed_reason_code=ReasonCode.DOCTOR_REJECT.value,
        closed_reason_ru="Бесплодие",
        closed_reason_uz="Bepushtlik",
    )
    out = build_track_b_line(state)
    assert "❌ <b>1-shifokor</b>" in out
    assert "«Bepushtlik»" in out


# ─────────────────────────────────────────────────────────────────────────
# CLOSED_NEGATIVE substage=treatment (not_treated)
# ─────────────────────────────────────────────────────────────────────────


def test_closed_negative_treatment_failed_ru(ru_lang: None) -> None:
    _ = ru_lang
    state = AnalysisTrackState(
        kind=TrackStateKind.CLOSED_NEGATIVE,
        substage="treatment",
        treatment_end_date=date(2026, 5, 2),
        closed_reason_code=ReasonCode.NOT_TREATED.value,
        closed_reason_ru="Бросила",
        closed_reason_uz="Tashladi",
    )
    assert build_track_b_line(state) == "❌ <b>Лечение</b> 2 мая\n«Бросила»"


def test_closed_negative_treatment_failed_uz(uz_lang: None) -> None:
    _ = uz_lang
    state = AnalysisTrackState(
        kind=TrackStateKind.CLOSED_NEGATIVE,
        substage="treatment",
        treatment_end_date=date(2026, 5, 2),
        closed_reason_code=ReasonCode.NOT_TREATED.value,
        closed_reason_ru="Бросила",
        closed_reason_uz="Tashladi",
    )
    out = build_track_b_line(state)
    assert "❌ <b>Davolash</b>" in out
    assert "«Tashladi»" in out


# ─────────────────────────────────────────────────────────────────────────
# Defensive: missing substage / dates / unknown kind → "" (not crash)
# ─────────────────────────────────────────────────────────────────────────


def test_unknown_substage_returns_empty(ru_lang: None) -> None:
    _ = ru_lang
    state = AnalysisTrackState(
        kind=TrackStateKind.CLOSED_NEGATIVE,
        substage=None,
        closed_at=date(2026, 5, 18),
    )
    assert build_track_b_line(state) == ""


def test_appointment_substage_no_date_returns_empty(ru_lang: None) -> None:
    _ = ru_lang
    state = AnalysisTrackState(
        kind=TrackStateKind.ANALYSIS_ACTIVE,
        substage="appointment",
        appointment_date=None,
    )
    assert build_track_b_line(state) == ""


# ─────────────────────────────────────────────────────────────────────────
# HTML-escape on user-supplied short
# ─────────────────────────────────────────────────────────────────────────


def test_short_escapes_html_metachars_in_treatment(ru_lang: None) -> None:
    _ = ru_lang
    state = AnalysisTrackState(
        kind=TrackStateKind.TREATMENT_ACTIVE,
        treatment_end_date=date(2026, 6, 14),
        short_ru="<script>",
        short_uz="<script>",
    )
    line = build_track_b_line(state)
    assert "<script>" not in line
    assert "&lt;script&gt;" in line


def test_short_escapes_html_metachars_in_closed_negative(ru_lang: None) -> None:
    _ = ru_lang
    state = AnalysisTrackState(
        kind=TrackStateKind.CLOSED_NEGATIVE,
        substage="appointment",
        appointment_date=date(2026, 4, 22),
        closed_reason_code=ReasonCode.NO_SHOW.value,
        closed_reason_ru="<b>x</b>",
    )
    line = build_track_b_line(state)
    assert "&lt;b&gt;x&lt;/b&gt;" in line


# ─────────────────────────────────────────────────────────────────────────
# WAITING_DONOR_VERDICT — sur+donor program, 1st ok, waiting for 2nd doctor
# ─────────────────────────────────────────────────────────────────────────


def test_waiting_donor_verdict_ru(ru_lang: None) -> None:
    _ = ru_lang
    state = AnalysisTrackState(
        kind=TrackStateKind.WAITING_DONOR_VERDICT,
        substage="donor_2nd_waiting",
        donor_verdict_at=date(2026, 5, 22),
        verdict="ok",
    )
    assert build_track_b_line(state) == "🥼🥼 <b>2-й врач</b> 22 мая"


def test_waiting_donor_verdict_uz(uz_lang: None) -> None:
    _ = uz_lang
    state = AnalysisTrackState(
        kind=TrackStateKind.WAITING_DONOR_VERDICT,
        substage="donor_2nd_waiting",
        donor_verdict_at=date(2026, 5, 22),
        verdict="ok",
    )
    out = build_track_b_line(state)
    assert "🥼🥼" in out
    assert "<b>2-shifokor</b>" in out
    assert "22 may" in out


def test_waiting_donor_verdict_no_date_returns_empty(ru_lang: None) -> None:
    _ = ru_lang
    state = AnalysisTrackState(
        kind=TrackStateKind.WAITING_DONOR_VERDICT,
        substage="donor_2nd_waiting",
        donor_verdict_at=None,
    )
    assert build_track_b_line(state) == ""


# ─────────────────────────────────────────────────────────────────────────
# CLOSED_SUCCESS substage=doctor_2nd, verdict=ok (full sur+donor success)
# ─────────────────────────────────────────────────────────────────────────


def test_closed_success_doctor_2nd_ok_ru(ru_lang: None) -> None:
    _ = ru_lang
    state = AnalysisTrackState(
        kind=TrackStateKind.CLOSED_SUCCESS,
        substage="doctor_2nd",
        closed_at=date(2026, 5, 22),
        verdict="ok",
    )
    assert build_track_b_line(state) == "✅ <b>2-й врач</b> 22 мая"


def test_closed_success_doctor_2nd_ok_uz(uz_lang: None) -> None:
    _ = uz_lang
    state = AnalysisTrackState(
        kind=TrackStateKind.CLOSED_SUCCESS,
        substage="doctor_2nd",
        closed_at=date(2026, 5, 22),
        verdict="ok",
    )
    out = build_track_b_line(state)
    assert "✅ <b>2-shifokor</b>" in out
    assert "22 may" in out


# ─────────────────────────────────────────────────────────────────────────
# CLOSED_SUCCESS substage=doctor_2nd, verdict=rejected (effective downgrade)
# ─────────────────────────────────────────────────────────────────────────


def test_closed_success_doctor_2nd_rejected_ru(ru_lang: None) -> None:
    _ = ru_lang
    state = AnalysisTrackState(
        kind=TrackStateKind.CLOSED_SUCCESS,
        substage="doctor_2nd",
        closed_at=date(2026, 5, 22),
        verdict="rejected",
        donor_short_ru="Низкий АМГ",
        donor_short_uz="Past AMG",
        donor_full_ru="АМГ ниже нормы для донорства",
        donor_full_uz="AMG donorlik uchun normadan past",
    )
    assert build_track_b_line(state) == "❌ <b>2-й врач</b> 22 мая\n«Низкий АМГ»"


def test_closed_success_doctor_2nd_rejected_uz(uz_lang: None) -> None:
    _ = uz_lang
    state = AnalysisTrackState(
        kind=TrackStateKind.CLOSED_SUCCESS,
        substage="doctor_2nd",
        closed_at=date(2026, 5, 22),
        verdict="rejected",
        donor_short_ru="Низкий АМГ",
        donor_short_uz="Past AMG",
    )
    out = build_track_b_line(state)
    assert "❌ <b>2-shifokor</b>" in out
    assert "«Past AMG»" in out
    assert "Низкий АМГ" not in out


def test_closed_success_doctor_2nd_rejected_short_html_escaped(
    ru_lang: None,
) -> None:
    _ = ru_lang
    state = AnalysisTrackState(
        kind=TrackStateKind.CLOSED_SUCCESS,
        substage="doctor_2nd",
        closed_at=date(2026, 5, 22),
        verdict="rejected",
        donor_short_ru="<script>",
        donor_short_uz="<script>",
    )
    out = build_track_b_line(state)
    assert "<script>" not in out
    assert "&lt;script&gt;" in out
