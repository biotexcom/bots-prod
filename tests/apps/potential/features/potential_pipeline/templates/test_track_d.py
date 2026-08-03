"""UZ-branch coverage for Track D templates (templates.md §11)."""

from __future__ import annotations

from apps.potential.features.potential_pipeline.templates.track_d import (
    SubDifTemplates,
    SubFinalNewTemplates,
)
from libs.core.i18n import _lang_var


def test_sub_dif_templates_uz_branch() -> None:
    token = _lang_var.set("uz")
    try:
        assert SubDifTemplates.body() == "💉 DIF"
        assert SubDifTemplates.btn_injected() == "🟢 Yuborildi"
        assert SubDifTemplates.btn_skipped() == "❌ Bekor qilish"
        assert SubDifTemplates.btn_reschedule() == "📅 Ko'chirish"
        assert SubDifTemplates.btn_back() == "◀ Orqaga"
    finally:
        _lang_var.reset(token)


def test_sub_final_new_templates_uz_branch() -> None:
    token = _lang_var.set("uz")
    try:
        assert SubFinalNewTemplates.body() == "✈️ Parvoz"
        assert SubFinalNewTemplates.btn_flown() == "🟢 Uchib ketdi"
        assert SubFinalNewTemplates.btn_not_flown() == "❌ Uchib ketmadi"
        assert SubFinalNewTemplates.btn_reschedule() == "📅 Ko'chirish"
        assert SubFinalNewTemplates.btn_back() == "◀ Orqaga"
    finally:
        _lang_var.reset(token)
