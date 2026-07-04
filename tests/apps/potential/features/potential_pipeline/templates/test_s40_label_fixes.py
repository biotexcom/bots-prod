"""S40 label fixes — Bugs 16, 20 (Bug 2 screen deleted in 1c §4.4)."""

from __future__ import annotations

from apps.potential.features.potential_pipeline.templates.analysis_templates import (
    SubAnalysesWaitingTemplates,
    SubDonorVerdictTemplates,
)
from libs.core.i18n import _lang_var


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


class TestProducerDialogTemplates:
    def test_btn_back_uz(self) -> None:
        from apps.potential.features.potential_pipeline.templates.analysis_templates import (  # noqa: E501
            ProducerDialogTemplates,
        )

        _lang_var.set("uz")
        try:
            assert ProducerDialogTemplates.btn_back() == "◀ Orqaga"
            assert "Laboratoriyaga yuborildi" in ProducerDialogTemplates.toast_sent()
        finally:
            _lang_var.set("ru")

    def test_toast_ru(self) -> None:
        from apps.potential.features.potential_pipeline.templates.analysis_templates import (  # noqa: E501
            ProducerDialogTemplates,
        )

        _lang_var.set("ru")
        assert "Отправлено в лабораторию" in ProducerDialogTemplates.toast_sent()
