"""Tests for disposition templates."""

import pytest

from apps.call_bot.features.trainee.templates.disposition import DispositionTemplates
from apps.call_bot.models.enums import Disposition
from libs.core.i18n import _lang_var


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

    def test_btn_no_answer_merged_label_ru(self) -> None:
        token = _lang_var.set("ru")
        try:
            assert DispositionTemplates.btn_no_answer() == "📵 Не дозвонилась"
        finally:
            _lang_var.reset(token)

    def test_btn_no_answer_merged_label_uz(self) -> None:
        token = _lang_var.set("uz")
        try:
            assert DispositionTemplates.btn_no_answer() == "📵 Bog'lana olmadi"
        finally:
            _lang_var.reset(token)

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


class TestConfirmTemplates:
    def test_confirm_question_embeds_button_label(self) -> None:
        text = DispositionTemplates.confirm_question("not_exists")
        assert text == "<b>«🚫 Номер не существует»?</b>"

    def test_confirm_question_uz(self) -> None:
        token = _lang_var.set("uz")
        try:
            text = DispositionTemplates.confirm_question("no_answer")
        finally:
            _lang_var.reset(token)
        assert text == "<b>«📵 Bog'lana olmadi»?</b>"

    @pytest.mark.parametrize(
        ("method", "ru", "uz"),
        [
            ("btn_confirm_yes", "✅ Да", "✅ Ha"),
            ("btn_confirm_yes_trash", "🗑 Да, в корзину", "🗑 Ha, savatga"),
            ("btn_confirm_no", "◀ Нет", "◀ Yo'q"),
        ],
    )
    def test_confirm_buttons_bilingual(self, method: str, ru: str, uz: str) -> None:
        assert getattr(DispositionTemplates, method)() == ru
        token = _lang_var.set("uz")
        try:
            assert getattr(DispositionTemplates, method)() == uz
        finally:
            _lang_var.reset(token)
