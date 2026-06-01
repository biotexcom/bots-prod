"""Tests for disposition templates."""

import pytest

from call_bot.features.trainee.templates.disposition import DispositionTemplates
from call_bot.models.enums import Disposition
from libs.i18n import _lang_var


class TestDispositionTemplates:
    @pytest.mark.parametrize(
        "method",
        [
            "btn_wants_program",
            "btn_thinking",
            "btn_rejected",
            "btn_wrong_gender",
            "btn_not_talked",
            "btn_no_audio",
            "btn_no_answer",
            "btn_busy",
            "btn_phone_off",
            "btn_unavailable",
            "btn_blocked",
            "btn_not_exists",
            "btn_wrong_number",
        ],
    )
    def test_button_text_non_empty(self, method: str) -> None:
        text = getattr(DispositionTemplates, method)()
        assert text
        assert isinstance(text, str)

    @pytest.mark.parametrize("disp", list(Disposition))
    def test_selected_text_covers_all(self, disp: Disposition) -> None:
        text = DispositionTemplates.selected_text(disp.value)
        assert text
        assert isinstance(text, str)

    def test_selected_text_unknown_returns_value(self) -> None:
        assert DispositionTemplates.selected_text("unknown_value") == "unknown_value"

    def test_sheets_potential_icon_wants_program(self) -> None:
        assert DispositionTemplates.sheets_potential_icon("wants_program") == "🟢"

    def test_sheets_potential_icon_thinking(self) -> None:
        assert DispositionTemplates.sheets_potential_icon("thinking") == "💬"

    def test_sheets_potential_icon_unknown_returns_fallback(self) -> None:
        assert DispositionTemplates.sheets_potential_icon("rejected") == "❓"

    def test_sheets_potential_icon_manually_added(self) -> None:
        assert DispositionTemplates.sheets_potential_icon("manually_added") == "➕"

    def test_pipeline_error_ru(self) -> None:
        token = _lang_var.set("ru")
        try:
            assert DispositionTemplates.pipeline_error() == (
                "Что-то пошло не так, попробуйте позже. Менеджер уведомлён."
            )
        finally:
            _lang_var.reset(token)

    def test_pipeline_error_uz_branch(self) -> None:
        token = _lang_var.set("uz")
        try:
            assert DispositionTemplates.pipeline_error() == (
                "Nimadir xato ketdi, keyinroq urinib ko'ring. Menejerga xabar berildi."
            )
        finally:
            _lang_var.reset(token)
