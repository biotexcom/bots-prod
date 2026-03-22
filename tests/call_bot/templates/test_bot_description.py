"""Tests for bot description templates."""

import dataclasses

from call_bot.templates.bot_description import CallBotDescriptionTemplates


class TestCallBotDescriptionTemplates:
    def test_is_frozen_dataclass(self) -> None:
        assert dataclasses.is_dataclass(CallBotDescriptionTemplates)
        assert CallBotDescriptionTemplates.__dataclass_params__.frozen is True  # type: ignore[attr-defined]

    def test_description_ru(self) -> None:
        result = CallBotDescriptionTemplates.description_ru()
        assert isinstance(result, str)
        assert len(result) > 0

    def test_description_uz(self) -> None:
        result = CallBotDescriptionTemplates.description_uz()
        assert isinstance(result, str)
        assert len(result) > 0

    def test_bot_name(self) -> None:
        result = CallBotDescriptionTemplates.bot_name()
        assert result == "Call Bot"

    def test_short_description_ru(self) -> None:
        result = CallBotDescriptionTemplates.short_description_ru()
        assert isinstance(result, str)
        assert len(result) > 0

    def test_short_description_uz(self) -> None:
        result = CallBotDescriptionTemplates.short_description_uz()
        assert isinstance(result, str)
        assert len(result) > 0
