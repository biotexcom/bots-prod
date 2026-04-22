"""Tests for libs.telegram.topics wrappers."""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from libs.telegram import topics


@pytest.fixture
def bot() -> AsyncMock:
    return AsyncMock()


async def test_create_topic_calls_bot_api(bot: AsyncMock) -> None:
    bot.create_forum_topic.return_value = SimpleNamespace(message_thread_id=123)
    thread_id = await topics.create_topic(
        bot,
        chat_id=42,
        name="⭐ Потенциальные",
    )
    bot.create_forum_topic.assert_awaited_once_with(
        chat_id=42,
        name="⭐ Потенциальные",
        icon_color=topics.DEFAULT_ICON_COLOR,
    )
    assert thread_id == 123


async def test_create_topic_custom_icon_color(bot: AsyncMock) -> None:
    bot.create_forum_topic.return_value = SimpleNamespace(message_thread_id=99)
    await topics.create_topic(
        bot,
        chat_id=42,
        name="x",
        icon_color=13_338_331,
    )
    bot.create_forum_topic.assert_awaited_once_with(
        chat_id=42,
        name="x",
        icon_color=13_338_331,
    )


async def test_hide_topic_calls_close_forum_topic(bot: AsyncMock) -> None:
    await topics.hide_topic(bot, chat_id=42, thread_id=7)
    bot.close_forum_topic.assert_awaited_once_with(
        chat_id=42,
        message_thread_id=7,
    )


async def test_unhide_topic_calls_reopen_forum_topic(bot: AsyncMock) -> None:
    await topics.unhide_topic(bot, chat_id=42, thread_id=7)
    bot.reopen_forum_topic.assert_awaited_once_with(
        chat_id=42,
        message_thread_id=7,
    )


async def test_delete_topic_calls_bot_api(bot: AsyncMock) -> None:
    await topics.delete_topic(bot, chat_id=42, thread_id=7)
    bot.delete_forum_topic.assert_awaited_once_with(
        chat_id=42,
        message_thread_id=7,
    )
