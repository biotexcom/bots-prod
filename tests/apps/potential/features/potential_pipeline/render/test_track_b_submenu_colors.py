"""S36 — treatment button RED/GREEN + popup text."""

from __future__ import annotations

from datetime import date

import pytest

from apps.potential.features.potential_pipeline.render.sub_track_b_menu import (
    _doctor_2nd_btn_style,
    _treatment_btn_style,
)
from apps.potential.features.potential_pipeline.templates.analysis_templates import (
    ProgramChoiceTemplates,
)
from apps.potential.features.potential_pipeline.templates.track_b_menu import (
    TrackBMenuTemplates,
)
from apps.potential.models.enums import TrackBStageKind
from apps.potential.services.program_age_block import (
    ProgramAgeBlock,
    compute_program_age_block,
)
from libs.core.i18n import _lang_var


def _blk(
    *,
    dob: date | None = None,
    anketa_age: int | None = None,
    effective_program: str | None = None,
    donor_rejected: bool = False,
    today: date | None = date(2026, 7, 8),
) -> ProgramAgeBlock:
    return compute_program_age_block(
        dob=dob,
        anketa_age=anketa_age,
        effective_program=effective_program,
        donor_rejected=donor_rejected,
        today=today,
    )


def test_treatment_empty_is_danger() -> None:
    assert _treatment_btn_style(TrackBStageKind.EMPTY) == "danger"


def test_treatment_active_is_success() -> None:
    assert _treatment_btn_style(TrackBStageKind.ACTIVE) == "success"


def test_treatment_closed_success_is_danger() -> None:
    assert _treatment_btn_style(TrackBStageKind.CLOSED_SUCCESS) == "danger"


def test_treatment_closed_negative_is_danger() -> None:
    assert _treatment_btn_style(TrackBStageKind.CLOSED_NEGATIVE) == "danger"


def test_popup_treatment_not_active_ru() -> None:
    text = TrackBMenuTemplates.popup_treatment_not_active()
    assert "врач" in text.lower() or "назначает" in text.lower()


def test_popup_treatment_not_active_uz() -> None:
    _lang_var.set("uz")
    try:
        text = TrackBMenuTemplates.popup_treatment_not_active()
        assert "shifokor" in text.lower() or "belgilaydi" in text.lower()
    finally:
        _lang_var.set("ru")


# ---------- S49-deploy: doctor_2nd age-based button color ----------


@pytest.mark.parametrize(
    ("age", "expected"),
    [(31, "primary"), (32, "danger"), (45, "danger"), (None, "primary")],
)
def test_doctor_2nd_btn_style_age_boundary(age: int | None, expected: str) -> None:
    assert (
        _doctor_2nd_btn_style(TrackBStageKind.EMPTY, _blk(anketa_age=age)) == expected
    )


def test_doctor_2nd_btn_style_active_young_is_success() -> None:
    style = _doctor_2nd_btn_style(TrackBStageKind.ACTIVE, _blk(anketa_age=25))
    assert style == "success"


def test_doctor_2nd_btn_style_active_old_still_danger() -> None:
    style = _doctor_2nd_btn_style(TrackBStageKind.ACTIVE, _blk(anketa_age=45))
    assert style == "danger"


def test_doctor_2nd_red_when_donor_rejected() -> None:
    # the style previously missed the doctor-rejection cause (age-only)
    blk = _blk(anketa_age=25, donor_rejected=True)
    assert _doctor_2nd_btn_style(TrackBStageKind.EMPTY, blk) == "danger"


def test_doctor_2nd_blue_when_no_block() -> None:
    assert _doctor_2nd_btn_style(TrackBStageKind.EMPTY, None) == "primary"


def test_popup_donor_rejected_2nd_bilingual() -> None:
    _lang_var.set("ru")
    assert "Врач отказал" in ProgramChoiceTemplates.popup_donor_rejected_2nd()
    _lang_var.set("uz")
    assert "Shifokor" in ProgramChoiceTemplates.popup_donor_rejected_2nd()
    _lang_var.set("ru")
