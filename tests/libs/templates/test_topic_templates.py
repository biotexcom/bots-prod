"""Tests for shared topic + bot description templates."""

from libs.templates.bot_description import BotDescriptionTemplates
from libs.templates.topic import TopicTemplates


class TestTopicTemplates:
    def test_no_access_returns_string(self) -> None:
        assert isinstance(TopicTemplates.no_access(), str)

    def test_use_menu_buttons_returns_string(self) -> None:
        assert isinstance(TopicTemplates.use_menu_buttons(), str)

    def test_cleared_returns_string(self) -> None:
        assert isinstance(TopicTemplates.cleared(), str)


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
