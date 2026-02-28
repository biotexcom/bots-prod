"""Tests for bot description lifecycle templates."""

import dataclasses
from unittest.mock import patch

from call_bot.templates.bot_description import BotDescriptionTemplates


class TestBotDescriptionTemplates:
    def test_is_frozen_dataclass(self) -> None:
        assert dataclasses.is_dataclass(BotDescriptionTemplates)
        assert BotDescriptionTemplates.__dataclass_params__.frozen is True  # type: ignore[attr-defined]

    def test_bot_description_ru(self) -> None:
        with patch("call_bot.i18n.get_settings") as mock:
            mock.return_value.bot_lang = "ru"
            result = BotDescriptionTemplates.bot_description()
            assert isinstance(result, str)
            assert len(result) > 0

    def test_bot_description_uz(self) -> None:
        with patch("call_bot.i18n.get_settings") as mock:
            mock.return_value.bot_lang = "uz"
            result = BotDescriptionTemplates.bot_description()
            assert isinstance(result, str)
            assert len(result) > 0

    def test_cmd_start_description_ru(self) -> None:
        with patch("call_bot.i18n.get_settings") as mock:
            mock.return_value.bot_lang = "ru"
            result = BotDescriptionTemplates.cmd_start()
            assert isinstance(result, str)
            assert len(result) > 0
