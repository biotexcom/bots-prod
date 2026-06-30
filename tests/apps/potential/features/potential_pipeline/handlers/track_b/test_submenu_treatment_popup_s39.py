"""Phase S39 — treatment popup + ✏️ Изменить button rename."""

from __future__ import annotations

from apps.potential.features.potential_pipeline.templates.analysis_templates import (
    SubTreatmentTemplates,
)
from apps.potential.features.potential_pipeline.templates.track_b_menu import (
    TrackBMenuTemplates,
)
from libs.core.i18n import _lang_var


def test_popup_treatment_not_active() -> None:
    text = TrackBMenuTemplates.popup_treatment_not_active()
    assert "врач" in text.lower() or "shifokor" in text.lower()


def test_btn_prolong_renamed_to_edit_ru() -> None:
    text = SubTreatmentTemplates.btn_prolong()
    assert "✏️" in text
    assert "Изменить" in text


def test_btn_prolong_renamed_to_edit_uz() -> None:
    _lang_var.set("uz")
    try:
        text = SubTreatmentTemplates.btn_prolong()
        assert "✏️" in text
        assert "O'zgartirish" in text
    finally:
        _lang_var.set("ru")
