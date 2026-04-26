"""Per-language storage tests for setMyName / setMyDescription /
setMyShortDescription (Phase S8 Task 1.2)."""

from __future__ import annotations

import pytest

from tests.mock_server import MockBot


@pytest.mark.asyncio
async def test_set_my_name_default_and_uz() -> None:
    async with MockBot() as mock:
        await mock.bot.set_my_name(name="Bot RU default")
        await mock.bot.set_my_name(name="Bot UZ", language_code="uz")
        profile = mock.tracker.bot_profile
        assert profile.name == {"": "Bot RU default", "uz": "Bot UZ"}


@pytest.mark.asyncio
async def test_set_my_description_overwrites_same_language() -> None:
    async with MockBot() as mock:
        await mock.bot.set_my_description(description="v1")
        await mock.bot.set_my_description(description="v2")
        assert mock.tracker.bot_profile.description == {"": "v2"}


@pytest.mark.asyncio
async def test_set_my_description_independent_languages() -> None:
    async with MockBot() as mock:
        await mock.bot.set_my_description(description="ru desc")
        await mock.bot.set_my_description(description="uz desc", language_code="uz")
        assert mock.tracker.bot_profile.description == {
            "": "ru desc",
            "uz": "uz desc",
        }


@pytest.mark.asyncio
async def test_set_my_short_description_per_language() -> None:
    async with MockBot() as mock:
        await mock.bot.set_my_short_description(short_description="кратко")
        await mock.bot.set_my_short_description(
            short_description="qisqa", language_code="uz"
        )
        assert mock.tracker.bot_profile.short_description == {
            "": "кратко",
            "uz": "qisqa",
        }


@pytest.mark.asyncio
async def test_clear_resets_bot_profile() -> None:
    async with MockBot() as mock:
        await mock.bot.set_my_name(name="X")
        assert mock.tracker.bot_profile.name == {"": "X"}
        mock.clear()
        assert mock.tracker.bot_profile.name == {}
