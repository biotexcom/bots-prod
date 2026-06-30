"""DonorVerdictOkTemplates.btn_cancel bilingual label."""

from __future__ import annotations

from apps.potential.features.potential_pipeline.templates.analysis_templates import (
    DonorVerdictOkTemplates,
)
from libs.core.i18n import _lang_var


def test_btn_cancel_ru() -> None:
    _lang_var.set("ru")
    assert DonorVerdictOkTemplates.btn_cancel() == "◀ Отмена"


def test_btn_cancel_uz() -> None:
    _lang_var.set("uz")
    assert DonorVerdictOkTemplates.btn_cancel() == "◀ Bekor qilish"
