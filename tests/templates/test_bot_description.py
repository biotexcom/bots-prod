"""Tests for bot description lifecycle templates."""

import dataclasses

from libs.bot_info import BotDescriptionTemplates


class TestBotDescriptionTemplates:
    def test_is_frozen_dataclass(self) -> None:
        assert dataclasses.is_dataclass(BotDescriptionTemplates)
        assert BotDescriptionTemplates.__dataclass_params__.frozen is True  # type: ignore[attr-defined]

    def test_bot_description_ru(self) -> None:
        result = BotDescriptionTemplates.bot_description_ru()
        assert isinstance(result, str)
        assert len(result) > 0

    def test_bot_description_uz(self) -> None:
        result = BotDescriptionTemplates.bot_description_uz()
        assert isinstance(result, str)
        assert len(result) > 0

    def test_bot_name(self) -> None:
        result = BotDescriptionTemplates.bot_name()
        assert result == "Call Bot"

    def test_short_description_ru(self) -> None:
        result = BotDescriptionTemplates.short_description_ru()
        assert isinstance(result, str)
        assert len(result) > 0

    def test_short_description_uz(self) -> None:
        result = BotDescriptionTemplates.short_description_uz()
        assert isinstance(result, str)
        assert len(result) > 0
