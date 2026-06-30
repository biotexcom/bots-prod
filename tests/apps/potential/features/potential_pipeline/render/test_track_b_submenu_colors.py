"""S36 — treatment button RED/GREEN + popup text."""

from __future__ import annotations

import pytest

from apps.potential.features.potential_pipeline.render.sub_track_b_menu import (
    _doctor_2nd_btn_style,
    _treatment_btn_style,
)
from apps.potential.features.potential_pipeline.templates.track_b_menu import (
    TrackBMenuTemplates,
)
from apps.potential.models.enums import TrackBStageKind
from libs.core.i18n import _lang_var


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
    assert _doctor_2nd_btn_style(TrackBStageKind.EMPTY, age) == expected


def test_doctor_2nd_btn_style_active_young_is_success() -> None:
    assert _doctor_2nd_btn_style(TrackBStageKind.ACTIVE, 25) == "success"


def test_doctor_2nd_btn_style_active_old_still_danger() -> None:
    assert _doctor_2nd_btn_style(TrackBStageKind.ACTIVE, 45) == "danger"
