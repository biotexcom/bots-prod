"""Tests for libs/telegram/bot_info.py::setup_bot_info — get+compare before set."""

from unittest.mock import AsyncMock, MagicMock

import pytest
from aiogram import Bot

from libs.telegram.bot_info import setup_bot_info

NAME = "TestBot"
DESC_RU = "Description RU"
DESC_UZ = "Description UZ"
SHORT_RU = "Short RU"
SHORT_UZ = "Short UZ"


def _make_bot(
    *,
    current_name: str = NAME,
    current_desc_ru: str = DESC_RU,
    current_desc_uz: str = DESC_UZ,
    current_short_ru: str = SHORT_RU,
    current_short_uz: str = SHORT_UZ,
) -> AsyncMock:
    bot = AsyncMock(spec=Bot)

    name_obj = MagicMock()
    name_obj.name = current_name
    bot.get_my_name.return_value = name_obj

    def _get_desc(language_code: str | None = None) -> MagicMock:
        obj = MagicMock()
        obj.description = current_desc_uz if language_code == "uz" else current_desc_ru
        return obj

    bot.get_my_description.side_effect = _get_desc

    def _get_short(language_code: str | None = None) -> MagicMock:
        obj = MagicMock()
        obj.short_description = (
            current_short_uz if language_code == "uz" else current_short_ru
        )
        return obj

    bot.get_my_short_description.side_effect = _get_short

    return bot


@pytest.mark.asyncio
async def test_skips_set_when_values_unchanged() -> None:
    """When all current values match desired, no set_* method is called."""
    bot = _make_bot()

    await setup_bot_info(
        bot,
        name=NAME,
        description_ru=DESC_RU,
        description_uz=DESC_UZ,
        short_description_ru=SHORT_RU,
        short_description_uz=SHORT_UZ,
    )

    bot.set_my_name.assert_not_called()
    bot.set_my_description.assert_not_called()
    bot.set_my_short_description.assert_not_called()
    bot.delete_my_commands.assert_called_once()


@pytest.mark.asyncio
async def test_calls_set_when_name_differs() -> None:
    """When current name differs from desired, set_my_name is called with new value."""
    bot = _make_bot(current_name="OldName")

    await setup_bot_info(
        bot,
        name="NewName",
        description_ru=DESC_RU,
        description_uz=DESC_UZ,
        short_description_ru=SHORT_RU,
        short_description_uz=SHORT_UZ,
    )

    bot.set_my_name.assert_called_once_with("NewName")
    bot.set_my_description.assert_not_called()
    bot.set_my_short_description.assert_not_called()
    bot.delete_my_commands.assert_called_once()
