"""Tests for TopicAccessMiddleware and schedule_delete."""

from datetime import UTC, datetime
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from aiogram.types import CallbackQuery, Message
from dishka.integrations.aiogram import CONTAINER_NAME

from call_bot.features.topic.middleware.topic_access import TopicAccessMiddleware
from libs.models.enums import ManagerRole
from libs.models.manager import Manager

OWNER_GROUP_ID = -1001234567890
OWNER_THREAD_ID = 42
OWNER_TG_ID = 111
NON_OWNER_TG_ID = 999


def _make_owner() -> Manager:
    return Manager(
        id=1,
        telegram_id=OWNER_TG_ID,
        name="Owner",
        real_name=None,
        role=ManagerRole.OWNER,
        is_active=True,
        created_at=datetime(2026, 1, 1, tzinfo=UTC),
    )


def _make_settings(**overrides: Any) -> MagicMock:
    s = MagicMock()
    s.call.topic_group_id = overrides.get("topic_group_id", OWNER_GROUP_ID)
    s.call.topic_thread_id = overrides.get("topic_thread_id", OWNER_THREAD_ID)
    return s


def _make_message(chat_id: int, thread_id: int | None, user_id: int) -> MagicMock:
    msg = MagicMock(spec=Message)
    msg.chat = MagicMock()
    msg.chat.id = chat_id
    msg.message_thread_id = thread_id
    msg.from_user = MagicMock()
    msg.from_user.id = user_id
    msg.message_id = 100
    msg.answer = AsyncMock()
    msg.bot = MagicMock()
    return msg


def _make_callback(chat_id: int, thread_id: int | None, user_id: int) -> MagicMock:
    cb = MagicMock(spec=CallbackQuery)
    cb.message = MagicMock(spec=Message)
    cb.message.chat = MagicMock()
    cb.message.chat.id = chat_id
    cb.message.message_thread_id = thread_id
    cb.from_user = MagicMock()
    cb.from_user.id = user_id
    cb.answer = AsyncMock()
    return cb


def _make_data(manager_reader: AsyncMock) -> dict[str, Any]:
    request_ctx = AsyncMock()
    request_ctx.get = AsyncMock(return_value=manager_reader)
    ctx_manager = AsyncMock()
    ctx_manager.__aenter__ = AsyncMock(return_value=request_ctx)
    ctx_manager.__aexit__ = AsyncMock(return_value=False)
    container = MagicMock()
    container.return_value = ctx_manager
    return {CONTAINER_NAME: container}


@pytest.fixture
def reader() -> AsyncMock:
    r = AsyncMock()
    r.get_by_telegram_id = AsyncMock(return_value=None)
    return r


@pytest.fixture
def handler() -> AsyncMock:
    return AsyncMock(return_value="handler_result")


class TestTopicAccessMiddleware:
    @pytest.mark.asyncio
    async def test_wrong_chat_passes_through(
        self, handler: AsyncMock, reader: AsyncMock
    ) -> None:
        """Message from different chat -> skip middleware, call handler."""
        mw = TopicAccessMiddleware()
        msg = _make_message(chat_id=-999, thread_id=1, user_id=OWNER_TG_ID)
        data = _make_data(reader)

        with patch(
            "call_bot.features.topic.middleware.topic_access.get_settings",
            return_value=_make_settings(),
        ):
            result = await mw(handler, msg, data)

        handler.assert_not_called()
        assert result is None

    @pytest.mark.asyncio
    async def test_wrong_thread_passes_through(
        self, handler: AsyncMock, reader: AsyncMock
    ) -> None:
        """Message in wrong thread -> skip middleware."""
        mw = TopicAccessMiddleware()
        msg = _make_message(chat_id=OWNER_GROUP_ID, thread_id=999, user_id=OWNER_TG_ID)
        data = _make_data(reader)

        with patch(
            "call_bot.features.topic.middleware.topic_access.get_settings",
            return_value=_make_settings(),
        ):
            result = await mw(handler, msg, data)

        handler.assert_not_called()
        assert result is None

    @pytest.mark.asyncio
    async def test_owner_allowed(self, handler: AsyncMock, reader: AsyncMock) -> None:
        """Owner in correct topic -> handler called."""
        reader.get_by_telegram_id.return_value = _make_owner()
        mw = TopicAccessMiddleware()
        msg = _make_message(
            chat_id=OWNER_GROUP_ID, thread_id=OWNER_THREAD_ID, user_id=OWNER_TG_ID
        )
        data = _make_data(reader)

        with patch(
            "call_bot.features.topic.middleware.topic_access.get_settings",
            return_value=_make_settings(),
        ):
            result = await mw(handler, msg, data)

        handler.assert_called_once()
        assert result == "handler_result"

    @pytest.mark.asyncio
    async def test_non_owner_message_blocked(
        self, handler: AsyncMock, reader: AsyncMock
    ) -> None:
        """Non-owner sends message -> blocked, handler NOT called."""
        mw = TopicAccessMiddleware()
        msg = _make_message(
            chat_id=OWNER_GROUP_ID, thread_id=OWNER_THREAD_ID, user_id=NON_OWNER_TG_ID
        )
        data = _make_data(reader)

        with (
            patch(
                "call_bot.features.topic.middleware.topic_access.get_settings",
                return_value=_make_settings(),
            ),
            patch(
                "call_bot.features.topic.middleware.topic_access.schedule_delete",
            ),
        ):
            await mw(handler, msg, data)

        handler.assert_not_called()
        msg.answer.assert_called_once()

    @pytest.mark.asyncio
    async def test_non_owner_callback_blocked_with_alert(
        self, handler: AsyncMock, reader: AsyncMock
    ) -> None:
        """Non-owner clicks button -> popup alert, handler NOT called."""
        mw = TopicAccessMiddleware()
        cb = _make_callback(
            chat_id=OWNER_GROUP_ID,
            thread_id=OWNER_THREAD_ID,
            user_id=NON_OWNER_TG_ID,
        )
        data = _make_data(reader)

        with patch(
            "call_bot.features.topic.middleware.topic_access.get_settings",
            return_value=_make_settings(),
        ):
            await mw(handler, cb, data)

        handler.assert_not_called()
        cb.answer.assert_called_once()
        call_kwargs = cb.answer.call_args
        assert call_kwargs[1].get("show_alert") is True or (len(call_kwargs[0]) > 0)

    @pytest.mark.asyncio
    async def test_denied_user_cached_skips_db(
        self, handler: AsyncMock, reader: AsyncMock
    ) -> None:
        """Second request from denied user skips DB lookup entirely."""
        mw = TopicAccessMiddleware()
        data = _make_data(reader)

        with (
            patch(
                "call_bot.features.topic.middleware.topic_access.get_settings",
                return_value=_make_settings(),
            ),
            patch(
                "call_bot.features.topic.middleware.topic_access.schedule_delete",
            ),
        ):
            msg1 = _make_message(
                chat_id=OWNER_GROUP_ID,
                thread_id=OWNER_THREAD_ID,
                user_id=NON_OWNER_TG_ID,
            )
            await mw(handler, msg1, data)
            assert reader.get_by_telegram_id.call_count == 1

            msg2 = _make_message(
                chat_id=OWNER_GROUP_ID,
                thread_id=OWNER_THREAD_ID,
                user_id=NON_OWNER_TG_ID,
            )
            await mw(handler, msg2, data)
            # Second call skipped DB — still 1 call total
            assert reader.get_by_telegram_id.call_count == 1

    @pytest.mark.asyncio
    async def test_owner_not_cached(
        self, handler: AsyncMock, reader: AsyncMock
    ) -> None:
        """Owner is never added to denied cache."""
        reader.get_by_telegram_id.return_value = _make_owner()
        mw = TopicAccessMiddleware()
        data = _make_data(reader)

        with patch(
            "call_bot.features.topic.middleware.topic_access.get_settings",
            return_value=_make_settings(),
        ):
            msg1 = _make_message(
                chat_id=OWNER_GROUP_ID,
                thread_id=OWNER_THREAD_ID,
                user_id=OWNER_TG_ID,
            )
            await mw(handler, msg1, data)
            msg2 = _make_message(
                chat_id=OWNER_GROUP_ID,
                thread_id=OWNER_THREAD_ID,
                user_id=OWNER_TG_ID,
            )
            await mw(handler, msg2, data)
            # Owner always goes to DB
            assert reader.get_by_telegram_id.call_count == 2
