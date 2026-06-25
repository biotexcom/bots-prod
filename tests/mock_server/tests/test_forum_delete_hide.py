"""Tests for deleteForumTopic + hideGeneralForumTopic mock parity (MED0 D8)."""

import pytest
from aiogram.exceptions import TelegramBadRequest

from tests.mock_server import MockBot

GROUP_CHAT_ID = -1001234567890


async def test_delete_forum_topic_removes_thread() -> None:
    async with MockBot() as mock:
        topic = await mock.bot.create_forum_topic(chat_id=GROUP_CHAT_ID, name="t")
        ok = await mock.bot.delete_forum_topic(
            chat_id=GROUP_CHAT_ID, message_thread_id=topic.message_thread_id
        )
        assert ok is True
        with pytest.raises(TelegramBadRequest, match="thread not found"):
            await mock.bot.delete_forum_topic(
                chat_id=GROUP_CHAT_ID, message_thread_id=topic.message_thread_id
            )


async def test_hide_general_forum_topic_returns_true() -> None:
    async with MockBot() as mock:
        ok = await mock.bot.hide_general_forum_topic(chat_id=GROUP_CHAT_ID)
        assert ok is True
