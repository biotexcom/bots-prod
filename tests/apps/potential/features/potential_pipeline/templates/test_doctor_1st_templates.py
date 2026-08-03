"""UZ-branch coverage for SubDoctor1stTemplates (templates.md §11)."""

from __future__ import annotations

from apps.potential.features.potential_pipeline.templates.doctor_1st_templates import (
    SubDoctor1stTemplates,
)
from libs.core.i18n import _lang_var


def test_doctor_1st_templates_uz_branch() -> None:
    token = _lang_var.set("uz")
    try:
        assert SubDoctor1stTemplates.btn_ok() == "🟢 Mos keladi"
        assert SubDoctor1stTemplates.btn_treatment() == "🤒 Davolash"
        assert SubDoctor1stTemplates.btn_back() == "◀ Orqaga"
        assert SubDoctor1stTemplates.btn_rejected() == "🔴 Mos emas"
        assert SubDoctor1stTemplates.btn_reschedule() == "📅 Ko'chirish"
        assert (
            SubDoctor1stTemplates.prompt_treatment_supplement()
            == "<b>«⚠️ Joriy davolashni to'ldiring»</b>"
        )
    finally:
        _lang_var.reset(token)
