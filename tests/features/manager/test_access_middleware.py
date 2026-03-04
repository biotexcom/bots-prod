"""Tests for ManagerAccessMiddleware."""

from datetime import UTC, datetime
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import pytest
from aiogram.enums import ChatType
from aiogram.types import Message
from dishka.integrations.aiogram import CONTAINER_NAME

from call_bot.features.trainee.middleware.access import ManagerAccessMiddleware
from call_bot.models.enums import ManagerRole
from call_bot.models.manager import Manager

MANAGER_TG_ID = 111
UNKNOWN_TG_ID = 999


def _make_manager(
    *,
    telegram_id: int = MANAGER_TG_ID,
    is_active: bool = True,
    role: ManagerRole = ManagerRole.MANAGER,
) -> Manager:
    return Manager(
        id=1,
        telegram_id=telegram_id,
        name="Test",
        real_name=None,
        role=role,
        is_active=is_active,
        created_at=datetime(2026, 1, 1, tzinfo=UTC),
    )


def _make_message(user_id: int) -> MagicMock:
    msg = MagicMock(spec=Message)
    msg.from_user = MagicMock()
    msg.from_user.id = user_id
    msg.chat = MagicMock()
    msg.chat.id = user_id
    msg.chat.type = ChatType.PRIVATE
    msg.message_id = 100
    msg.answer = AsyncMock()
    msg.bot = MagicMock()
    return msg


def _make_data(reader: AsyncMock) -> dict[str, Any]:
    request_ctx = AsyncMock()
    request_ctx.get = AsyncMock(return_value=reader)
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


class TestManagerAccessMiddleware:
    @pytest.mark.asyncio
    async def test_active_manager_passes(
        self,
        handler: AsyncMock,
        reader: AsyncMock,
    ) -> None:
        reader.get_by_telegram_id.return_value = _make_manager()
        mw = ManagerAccessMiddleware()
        msg = _make_message(MANAGER_TG_ID)
        data = _make_data(reader)

        result = await mw(handler, msg, data)

        handler.assert_called_once()
        assert result == "handler_result"
        assert data["trainee"].telegram_id == MANAGER_TG_ID

    @pytest.mark.asyncio
    async def test_unknown_user_blocked(
        self,
        handler: AsyncMock,
        reader: AsyncMock,
    ) -> None:
        mw = ManagerAccessMiddleware()
        msg = _make_message(UNKNOWN_TG_ID)
        data = _make_data(reader)

        result = await mw(handler, msg, data)

        handler.assert_not_called()
        assert result is None
        msg.answer.assert_called_once()

    @pytest.mark.asyncio
    async def test_deactivated_manager_blocked(
        self,
        handler: AsyncMock,
        reader: AsyncMock,
    ) -> None:
        reader.get_by_telegram_id.return_value = _make_manager(is_active=False)
        mw = ManagerAccessMiddleware()
        msg = _make_message(MANAGER_TG_ID)
        data = _make_data(reader)

        result = await mw(handler, msg, data)

        handler.assert_not_called()
        assert result is None
        msg.answer.assert_called_once()

    @pytest.mark.asyncio
    async def test_unknown_user_replied_only_once(
        self,
        handler: AsyncMock,
        reader: AsyncMock,
    ) -> None:
        """Second message from same unknown user -> no reply (TTLCache)."""
        mw = ManagerAccessMiddleware()

        msg1 = _make_message(UNKNOWN_TG_ID)
        data1 = _make_data(reader)
        await mw(handler, msg1, data1)

        msg2 = _make_message(UNKNOWN_TG_ID)
        data2 = _make_data(reader)
        await mw(handler, msg2, data2)

        msg1.answer.assert_called_once()
        msg2.answer.assert_not_called()

    @pytest.mark.asyncio
    async def test_non_message_event_passes_through(
        self,
        handler: AsyncMock,
        reader: AsyncMock,
    ) -> None:
        """CallbackQuery and other events pass through to handler."""
        mw = ManagerAccessMiddleware()
        event = MagicMock()  # not a Message
        data = _make_data(reader)

        result = await mw(handler, event, data)

        handler.assert_called_once()
        assert result == "handler_result"
