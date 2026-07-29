"""S40 label fixes — what survives (Bug 2's screen deleted in 1c §4.4; Bug 16's
`SubDonorVerdictTemplates` deleted at fix-2 Post-work — the whole class lost its
screen in change 15; Bug 20's waiting sub-card died with 1d D5b)."""

from __future__ import annotations

from libs.core.i18n import _lang_var


class TestProducerDialogTemplates:
    def test_btn_back_uz(self) -> None:
        from apps.potential.features.potential_pipeline.templates.analysis_templates import (  # noqa: E501
            ProducerDialogTemplates,
        )

        _lang_var.set("uz")
        try:
            assert ProducerDialogTemplates.btn_back() == "◀ Orqaga"
        finally:
            _lang_var.set("ru")
