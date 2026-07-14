"""ф4: the conveyor blue 🥼 «ждём заключение» line on the doctor track lines."""

from __future__ import annotations

from datetime import date

from apps.potential.features.potential_pipeline.render.track_b_doctor_1st_line import (
    build_doctor_1st_lines,
)
from apps.potential.features.potential_pipeline.render.track_b_doctor_2nd_line import (
    build_doctor_2nd_lines,
)
from apps.potential.models.doctor_1st_state import Doctor1stState
from apps.potential.models.doctor_2nd_state import Doctor2ndState
from apps.potential.models.enums import TrackBStageKind
from apps.potential.models.treatment_state import TreatmentState
from libs.core.i18n import _lang_var

_TODAY = date(2026, 7, 15)


def _d1(sent_on: date) -> Doctor1stState:
    return Doctor1stState(
        kind=TrackBStageKind.ACTIVE,
        awaiting_conclusion=True,
        sent_on=sent_on,
        send_id=10,
    )


def test_doctor_1st_blue_line_today() -> None:
    lines = build_doctor_1st_lines(_d1(_TODAY), TreatmentState(), today=_TODAY)
    assert len(lines) == 1
    assert lines[0].text.startswith("🔵 🥼 ")
    assert "ждём заключение" in lines[0].text
    assert "дн." not in lines[0].text  # no day counter on dispatch day


def test_doctor_1st_blue_line_with_day_counter() -> None:
    lines = build_doctor_1st_lines(
        _d1(date(2026, 7, 13)), TreatmentState(), today=_TODAY
    )
    assert "ждём заключение 2 дн." in lines[0].text


def test_doctor_2nd_blue_line_double_smock() -> None:
    state = Doctor2ndState(
        kind=TrackBStageKind.ACTIVE,
        awaiting_conclusion=True,
        sent_on=_TODAY,
        send_id=7,
    )
    lines = build_doctor_2nd_lines(state, today=_TODAY)
    assert lines[0].text.startswith("🔵 🥼🥼 ")


def test_doctor_1st_blue_line_uz_branch() -> None:
    _lang_var.set("uz")
    try:
        lines = build_doctor_1st_lines(_d1(_TODAY), TreatmentState(), today=_TODAY)
        assert "xulosani kutyapmiz" in lines[0].text
    finally:
        _lang_var.set("ru")


def test_legacy_active_scheduled_line_unchanged() -> None:
    # A legacy scheduled (non-conveyor) doctor_1st still renders its 🥼 date line.
    legacy = Doctor1stState(
        kind=TrackBStageKind.ACTIVE, scheduled_date=date(2026, 7, 20)
    )
    lines = build_doctor_1st_lines(legacy, TreatmentState(), today=_TODAY)
    assert lines and "ждём заключение" not in lines[0].text
