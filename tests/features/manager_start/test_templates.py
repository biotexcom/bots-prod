"""Tests for manager start templates."""

import dataclasses
from unittest.mock import patch

from call_bot.features.manager_start.templates import ManagerStartTemplates


class TestManagerStartTemplates:
    def test_is_frozen_dataclass(self) -> None:
        assert dataclasses.is_dataclass(ManagerStartTemplates)
        assert ManagerStartTemplates.__dataclass_params__.frozen is True  # type: ignore[attr-defined]

    def test_instruction_ru(self) -> None:
        with patch("call_bot.i18n.get_settings") as mock:
            mock.return_value.bot_lang = "ru"
            result = ManagerStartTemplates.instruction()
            assert isinstance(result, str)
            assert len(result) > 0

    def test_instruction_uz(self) -> None:
        with patch("call_bot.i18n.get_settings") as mock:
            mock.return_value.bot_lang = "uz"
            result = ManagerStartTemplates.instruction()
            assert isinstance(result, str)
            assert len(result) > 0

    def test_instruction_ru_differs_from_uz(self) -> None:
        with patch("call_bot.i18n.get_settings") as mock:
            mock.return_value.bot_lang = "ru"
            ru = ManagerStartTemplates.instruction()
        with patch("call_bot.i18n.get_settings") as mock:
            mock.return_value.bot_lang = "uz"
            uz = ManagerStartTemplates.instruction()
        assert ru != uz
