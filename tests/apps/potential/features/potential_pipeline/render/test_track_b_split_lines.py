"""tests/potential/features/potential_pipeline/render/test_track_b_split_lines.py"""

from __future__ import annotations

from datetime import date

from apps.potential.features.potential_pipeline.render.track_b_analyses_line import (
    build_analyses_lines,
)
from apps.potential.features.potential_pipeline.render.track_b_doctor_1st_line import (
    build_doctor_1st_lines,
)
from apps.potential.features.potential_pipeline.render.track_b_doctor_2nd_line import (
    build_doctor_2nd_lines,
)
from apps.potential.features.potential_pipeline.render.track_b_treatment_line import (
    build_treatment_lines,
)
from apps.potential.models.analyses_state import AnalysesState
from apps.potential.models.doctor_1st_state import Doctor1stState
from apps.potential.models.doctor_2nd_state import Doctor2ndState
from apps.potential.models.enums import TrackBStageKind
from apps.potential.models.treatment_state import TreatmentState

_TODAY = date(2026, 5, 25)


# -- 🧪 Analyses --
def test_analyses_empty() -> None:
    assert build_analyses_lines(AnalysesState(), _TODAY) == []


def test_analyses_active() -> None:
    lines = build_analyses_lines(
        AnalysesState(kind=TrackBStageKind.ACTIVE, appointment_date=date(2026, 5, 25)),
        _TODAY,
    )
    assert len(lines) == 1 and "🧪" in lines[0].text


def test_analyses_active_with_reschedule_accordion() -> None:
    lines = build_analyses_lines(
        AnalysesState(
            kind=TrackBStageKind.ACTIVE,
            appointment_date=date(2026, 6, 1),
            extension_count=1,
            full_ru="Заболела",
        ),
        _TODAY,
    )
    assert lines[0].full_ru == "Заболела"


def test_analyses_closed_success() -> None:
    lines = build_analyses_lines(
        AnalysesState(kind=TrackBStageKind.CLOSED_SUCCESS, closed_at=date(2026, 5, 25)),
        _TODAY,
    )
    assert "🟢" in lines[0].text and "🧪" in lines[0].text


def test_analyses_closed_negative() -> None:
    lines = build_analyses_lines(
        AnalysesState(
            kind=TrackBStageKind.CLOSED_NEGATIVE,
            appointment_date=date(2026, 5, 25),
            full_ru="Не пришла",
        ),
        _TODAY,
    )
    assert "❌" in lines[0].text and lines[0].full_ru == "Не пришла"


# -- 🤒 Treatment --
def test_treatment_empty() -> None:
    assert build_treatment_lines(TreatmentState(), _TODAY) == []


def test_treatment_active() -> None:
    lines = build_treatment_lines(
        TreatmentState(
            kind=TrackBStageKind.ACTIVE,
            treatment_end_date=date(2026, 6, 24),
            full_ru="Антибиотики",
        ),
        _TODAY,
    )
    assert "🤒" in lines[0].text and lines[0].full_ru == "Антибиотики"


def test_treatment_closed_success_keeps_accordion() -> None:
    """Design: Treatment accordion persists in CLOSED_SUCCESS (NEW behavior)."""
    lines = build_treatment_lines(
        TreatmentState(
            kind=TrackBStageKind.CLOSED_SUCCESS,
            treatment_end_date=date(2026, 6, 24),
            full_ru="Антибиотики",
        ),
        _TODAY,
    )
    assert "🟢" in lines[0].text and lines[0].full_ru == "Антибиотики"


def test_treatment_closed_negative() -> None:
    lines = build_treatment_lines(
        TreatmentState(
            kind=TrackBStageKind.CLOSED_NEGATIVE,
            closed_at=date(2026, 6, 20),
            full_ru="Бросила",
        ),
        _TODAY,
    )
    assert "❌" in lines[0].text and lines[0].full_ru == "Бросила"


# -- 🥼 Doctor 1st --
def test_doctor_1st_empty() -> None:
    assert build_doctor_1st_lines(Doctor1stState(), TreatmentState(), _TODAY) == []


def test_doctor_1st_active() -> None:
    lines = build_doctor_1st_lines(
        Doctor1stState(kind=TrackBStageKind.ACTIVE, scheduled_date=date(2026, 6, 10)),
        TreatmentState(),
        _TODAY,
    )
    assert len(lines) == 1 and "🥼" in lines[0].text


def test_doctor_1st_closed_success_no_accordion() -> None:
    lines = build_doctor_1st_lines(
        Doctor1stState(
            kind=TrackBStageKind.CLOSED_SUCCESS, closed_at=date(2026, 6, 10)
        ),
        TreatmentState(),
        _TODAY,
    )
    assert "🟢" in lines[0].text and lines[0].full_ru == ""


def test_doctor_1st_closed_negative_accordion() -> None:
    lines = build_doctor_1st_lines(
        Doctor1stState(
            kind=TrackBStageKind.CLOSED_NEGATIVE,
            closed_at=date(2026, 6, 10),
            full_ru="ИМТ",
        ),
        TreatmentState(),
        _TODAY,
    )
    assert "🔴" in lines[0].text and lines[0].full_ru == "ИМТ"


def test_doctor_1st_hidden_when_treatment_active_and_verdict_treatment() -> None:
    """🥼 hides when CLOSED_SUCCESS + treatment ACTIVE + verdict treatment_needed."""
    d = Doctor1stState(kind=TrackBStageKind.CLOSED_SUCCESS, verdict="treatment_needed")
    t = TreatmentState(
        kind=TrackBStageKind.ACTIVE, treatment_end_date=date(2026, 6, 24)
    )
    assert build_doctor_1st_lines(d, t, _TODAY) == []


def test_doctor_1st_visible_when_verdict_ok_and_treatment_active() -> None:
    """Design: if doctor said 🟢 Подходит while treatment ACTIVE, 🥼 is VISIBLE."""
    d = Doctor1stState(
        kind=TrackBStageKind.CLOSED_SUCCESS, closed_at=date(2026, 6, 10), verdict="ok"
    )
    t = TreatmentState(
        kind=TrackBStageKind.ACTIVE, treatment_end_date=date(2026, 6, 24)
    )
    lines = build_doctor_1st_lines(d, t, _TODAY)
    assert len(lines) == 1 and "🟢" in lines[0].text


# -- 🥼🥼 Doctor 2nd --
def test_doctor_2nd_empty() -> None:
    assert build_doctor_2nd_lines(Doctor2ndState(), _TODAY) == []


def test_doctor_2nd_active() -> None:
    lines = build_doctor_2nd_lines(
        Doctor2ndState(kind=TrackBStageKind.ACTIVE, scheduled_date=date(2026, 7, 20)),
        _TODAY,
    )
    assert "🥼🥼" in lines[0].text


def test_doctor_2nd_closed_negative_accordion() -> None:
    lines = build_doctor_2nd_lines(
        Doctor2ndState(
            kind=TrackBStageKind.CLOSED_NEGATIVE,
            closed_at=date(2026, 7, 20),
            donor_full_ru="Донор",
        ),
        _TODAY,
    )
    assert "🔴" in lines[0].text and lines[0].full_ru == "Донор"
