"""Tests for shared topic + bot description templates."""

import pytest

from libs.i18n import _lang_var
from libs.templates.bot_description import BotDescriptionTemplates
from libs.templates.topic import TopicTemplates


class TestTopicTemplates:
    def test_no_access_returns_string(self) -> None:
        assert isinstance(TopicTemplates.no_access(), str)

    def test_use_menu_buttons_returns_string(self) -> None:
        assert isinstance(TopicTemplates.use_menu_buttons(), str)

    def test_cleared_returns_string(self) -> None:
        assert isinstance(TopicTemplates.cleared(), str)

    @pytest.mark.parametrize(
        ("method", "ru_expected", "uz_expected"),
        [
            (
                "no_access",
                "⛔ Нет доступа к этому топику",
                "⛔ Bu topikka ruxsat yo'q",
            ),
            (
                "use_menu_buttons",
                "👆 Используйте кнопки меню",
                "👆 Menyu tugmalaridan foydalaning",
            ),
            (
                "cleared",
                "🗑 Сообщения удалены",
                "🗑 Xabarlar o'chirildi",
            ),
        ],
    )
    def test_bilingual_branches(
        self,
        method: str,
        ru_expected: str,
        uz_expected: str,
    ) -> None:
        fn = getattr(TopicTemplates, method)

        token = _lang_var.set("ru")
        try:
            assert fn() == ru_expected
        finally:
            _lang_var.reset(token)

        token = _lang_var.set("uz")
        try:
            assert fn() == uz_expected
        finally:
            _lang_var.reset(token)


class TestBotDescriptionTemplates:
    def test_bot_name(self) -> None:
        result = BotDescriptionTemplates.bot_name()
        assert isinstance(result, str)
        assert "Bitoexcom" in result

    def test_description_ru(self) -> None:
        result = BotDescriptionTemplates.description_ru()
        assert isinstance(result, str)
        assert "Biotexcom" in result

    def test_short_description_ru(self) -> None:
        result = BotDescriptionTemplates.short_description_ru()
        assert isinstance(result, str)
        assert "Biotexcom" in result
