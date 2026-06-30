"""S40 label fixes — Bugs 2, 16, 20."""

from __future__ import annotations

from apps.potential.features.potential_pipeline.templates.analysis_templates import (
    ProgramChoiceTemplates,
    SubAnalysesWaitingTemplates,
    SubDonorVerdictTemplates,
)
from libs.core.i18n import _lang_var


class TestBug2ProgramChoiceTitle:
    def test_screen_title_has_bold_and_guillemets(self) -> None:
        _lang_var.set("ru")
        result = ProgramChoiceTemplates.screen_title()
        assert "«<b>" in result
        assert "</b>»" in result

    def test_screen_title_uz(self) -> None:
        _lang_var.set("uz")
        try:
            result = ProgramChoiceTemplates.screen_title()
            assert "«<b>" in result
            assert "</b>»" in result
        finally:
            _lang_var.set("ru")


class TestBug16DoctorButtonLabels:
    def test_donor_verdict_ok_label(self) -> None:
        _lang_var.set("ru")
        result = SubDonorVerdictTemplates.btn_donor_ok()
        assert result == "🟢 Подходит"

    def test_donor_verdict_rejected_label(self) -> None:
        _lang_var.set("ru")
        result = SubDonorVerdictTemplates.btn_donor_rejected()
        assert result == "❌ Не подходит"

    def test_donor_verdict_ok_uz(self) -> None:
        _lang_var.set("uz")
        try:
            result = SubDonorVerdictTemplates.btn_donor_ok()
            assert "Mos" in result
        finally:
            _lang_var.set("ru")


class TestBug20AnalysesSubmitLabel:
    def test_btn_arrived_says_sdala(self) -> None:
        _lang_var.set("ru")
        result = SubAnalysesWaitingTemplates.btn_arrived()
        assert "Сдала" in result
        assert "Пришла" not in result

    def test_btn_arrived_uz(self) -> None:
        _lang_var.set("uz")
        try:
            result = SubAnalysesWaitingTemplates.btn_arrived()
            assert "Topshirdi" in result
        finally:
            _lang_var.set("ru")
