"""S26 template tests: dead code removed, prompts updated, popups added."""

from __future__ import annotations

from apps.potential.features.potential_pipeline.templates.archive_flow import (
    ArchiveFlowTemplates,
)
from apps.potential.features.potential_pipeline.templates.callback_flow import (
    CallbackFlowTemplates,
)
from apps.potential.features.potential_pipeline.templates.main_card import (
    MainCardTemplates,
)
from libs.core.i18n import _lang_var


class TestCallbackFlowTemplatesS26:
    def test_preconfirm_prompt_no_choose_reason(self) -> None:
        text = CallbackFlowTemplates.preconfirm_prompt()
        assert "Выбери причину" not in text
        assert "Sababni tanlang" not in text
        assert "↩️" in text

    def test_dead_code_removed(self) -> None:
        assert not hasattr(CallbackFlowTemplates, "text_confirm")
        assert not hasattr(CallbackFlowTemplates, "text_llm_failed")
        assert not hasattr(CallbackFlowTemplates, "text_manual_prompt")

    def test_preconfirm_uz(self) -> None:
        _lang_var.set("uz")
        try:
            text = CallbackFlowTemplates.preconfirm_prompt()
            assert "Sababni tanlang" not in text
        finally:
            _lang_var.set("ru")


class TestArchiveFlowTemplatesS26:
    def test_preconfirm_prompt_no_choose_reason(self) -> None:
        text = ArchiveFlowTemplates.preconfirm_prompt()
        assert "Выбери причину" not in text
        assert "Sababni tanlang" not in text
        assert "🗑" in text

    def test_dead_code_removed(self) -> None:
        assert not hasattr(ArchiveFlowTemplates, "text_confirm")
        assert not hasattr(ArchiveFlowTemplates, "text_llm_failed")
        assert not hasattr(ArchiveFlowTemplates, "text_manual_prompt")

    def test_preconfirm_uz(self) -> None:
        _lang_var.set("uz")
        try:
            text = ArchiveFlowTemplates.preconfirm_prompt()
            assert "Sababni tanlang" not in text
        finally:
            _lang_var.set("ru")


class TestPopupTemplatesS26:
    def test_popup_archived(self) -> None:
        text = MainCardTemplates.popup_archived()
        assert "🗑" in text
        assert "архив" in text.lower()

    def test_popup_returned_to_queue(self) -> None:
        text = MainCardTemplates.popup_returned_to_queue()
        assert "↩️" in text
        assert "обзвон" in text.lower()

    def test_popup_archived_uz(self) -> None:
        _lang_var.set("uz")
        try:
            text = MainCardTemplates.popup_archived()
            assert "Arxivga" in text
        finally:
            _lang_var.set("ru")

    def test_popup_returned_uz(self) -> None:
        _lang_var.set("uz")
        try:
            text = MainCardTemplates.popup_returned_to_queue()
            assert "Qo'ng'iroqqa" in text
        finally:
            _lang_var.set("ru")
