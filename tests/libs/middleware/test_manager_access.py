"""Tests for ManagerAccessMiddleware."""

from datetime import UTC, datetime
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import pytest
import structlog
from aiogram.enums import ChatType
from aiogram.types import CallbackQuery, Message
from dishka.integrations.aiogram import CONTAINER_NAME

from libs.middleware.feature.manager_access import ManagerAccessMiddleware
from libs.models.enums import ManagerRole
from libs.models.manager import Manager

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
        pseudonym="Test",
        real_name=None,
        role=role,
        is_active=is_active,
        created_at=datetime(2026, 1, 1, tzinfo=UTC),
    )


def _make_mw() -> ManagerAccessMiddleware:
    return ManagerAccessMiddleware(
        no_access_text=lambda: "No access",
        deactivated_text=lambda: "Deactivated",
        data_key="trainee",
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


def _make_callback(user_id: int) -> MagicMock:
    cb = MagicMock(spec=CallbackQuery)
    cb.from_user = MagicMock()
    cb.from_user.id = user_id
    cb.answer = AsyncMock()
    cb.message = MagicMock(spec=Message)
    cb.message.chat = MagicMock()
    cb.message.chat.type = ChatType.PRIVATE
    return cb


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
    async def test_grant_binds_manager_attribution(
        self,
        reader: AsyncMock,
    ) -> None:
        """On grant, manager_id (telegram_id) + manager (pseudonym) hit contextvars."""
        structlog.contextvars.clear_contextvars()
        reader.get_by_telegram_id.return_value = _make_manager()  # pseudonym="Test"
        mw = _make_mw()
        msg = _make_message(MANAGER_TG_ID)
        captured: dict[str, object] = {}

        async def capturing_handler(event: object, data: dict[str, object]) -> str:
            captured.update(structlog.contextvars.get_contextvars())
            return "ok"

        await mw(capturing_handler, msg, _make_data(reader))

        assert captured["manager_id"] == MANAGER_TG_ID
        assert captured["manager"] == "Test"
        structlog.contextvars.clear_contextvars()

    async def test_active_manager_passes(
        self,
        handler: AsyncMock,
        reader: AsyncMock,
    ) -> None:
        reader.get_by_telegram_id.return_value = _make_manager()
        mw = _make_mw()
        msg = _make_message(MANAGER_TG_ID)
        data = _make_data(reader)

        result = await mw(handler, msg, data)

        handler.assert_called_once()
        assert result == "handler_result"
        assert data["trainee"].telegram_id == MANAGER_TG_ID

    async def test_unknown_user_blocked(
        self,
        handler: AsyncMock,
        reader: AsyncMock,
    ) -> None:
        mw = _make_mw()
        msg = _make_message(UNKNOWN_TG_ID)
        data = _make_data(reader)

        result = await mw(handler, msg, data)

        handler.assert_not_called()
        assert result is None
        msg.answer.assert_called_once()

    async def test_deactivated_manager_blocked(
        self,
        handler: AsyncMock,
        reader: AsyncMock,
    ) -> None:
        reader.get_by_telegram_id.return_value = _make_manager(is_active=False)
        mw = _make_mw()
        msg = _make_message(MANAGER_TG_ID)
        data = _make_data(reader)

        result = await mw(handler, msg, data)

        handler.assert_not_called()
        assert result is None
        msg.answer.assert_called_once()

    async def test_unknown_user_replied_only_once(
        self,
        handler: AsyncMock,
        reader: AsyncMock,
    ) -> None:
        """Second message from same unknown user -> no reply (TTLCache)."""
        mw = _make_mw()

        msg1 = _make_message(UNKNOWN_TG_ID)
        data1 = _make_data(reader)
        await mw(handler, msg1, data1)

        msg2 = _make_message(UNKNOWN_TG_ID)
        data2 = _make_data(reader)
        await mw(handler, msg2, data2)

        msg1.answer.assert_called_once()
        msg2.answer.assert_not_called()

    async def test_callback_from_denied_user_gets_popup(
        self,
        handler: AsyncMock,
        reader: AsyncMock,
    ) -> None:
        """CallbackQuery from user in _denied cache -> popup alert, blocked."""
        mw = _make_mw()

        # First: deny via Message to populate cache
        msg = _make_message(UNKNOWN_TG_ID)
        data = _make_data(reader)
        await mw(handler, msg, data)
        handler.assert_not_called()

        # Now: CallbackQuery from same denied user -> popup alert
        cb = _make_callback(UNKNOWN_TG_ID)
        cb_data: dict[str, Any] = {}
        result = await mw(handler, cb, cb_data)

        assert result is None
        handler.assert_not_called()
        cb.answer.assert_called_once()
        call_kwargs = cb.answer.call_args
        assert call_kwargs.kwargs.get("show_alert") is False

    async def test_callback_from_unknown_user_blocked_via_db(
        self,
        handler: AsyncMock,
        reader: AsyncMock,
    ) -> None:
        """CallbackQuery from unknown user → DB check → denied (no passthrough)."""
        reader.get_by_telegram_id.return_value = None
        mw = _make_mw()
        cb = _make_callback(UNKNOWN_TG_ID)
        data = _make_data(reader)

        result = await mw(handler, cb, data)

        handler.assert_not_called()
        assert result is None

    async def test_callback_denied_user_always_gets_popup(
        self,
        handler: AsyncMock,
        reader: AsyncMock,
    ) -> None:
        """Denied user gets popup alert on every CallbackQuery (not just once)."""
        mw = _make_mw()

        # Deny via Message first
        msg = _make_message(UNKNOWN_TG_ID)
        data = _make_data(reader)
        await mw(handler, msg, data)

        # First CBQ -> popup
        cb1 = _make_callback(UNKNOWN_TG_ID)
        await mw(handler, cb1, _make_data(reader))
        cb1.answer.assert_called_once()

        # Second CBQ -> popup again (not silent like Message)
        cb2 = _make_callback(UNKNOWN_TG_ID)
        await mw(handler, cb2, _make_data(reader))
        cb2.answer.assert_called_once()


class TestCallbackQueryDbCheck:
    """CallbackQuery now uses same DB check as Message (via _allowed cache)."""

    async def test_active_trainee_callback_passes_with_cache(
        self,
        handler: AsyncMock,
        reader: AsyncMock,
    ) -> None:
        """First CBQ from active manager → DB check → allowed → cached."""
        reader.get_by_telegram_id.return_value = _make_manager()
        mw = _make_mw()
        cb = _make_callback(MANAGER_TG_ID)
        data = _make_data(reader)

        result = await mw(handler, cb, data)

        handler.assert_called_once()
        assert result == "handler_result"
        assert data["trainee"].telegram_id == MANAGER_TG_ID

    async def test_deactivated_trainee_callback_blocked(
        self,
        handler: AsyncMock,
        reader: AsyncMock,
    ) -> None:
        """CBQ from deactivated manager → DB check → denied."""
        reader.get_by_telegram_id.return_value = _make_manager(is_active=False)
        mw = _make_mw()
        cb = _make_callback(MANAGER_TG_ID)
        data = _make_data(reader)

        result = await mw(handler, cb, data)

        handler.assert_not_called()
        assert result is None
        cb.answer.assert_called_once()

    async def test_unknown_callback_blocked(
        self,
        handler: AsyncMock,
        reader: AsyncMock,
    ) -> None:
        """CBQ from unknown user → DB check → denied."""
        reader.get_by_telegram_id.return_value = None
        mw = _make_mw()
        cb = _make_callback(UNKNOWN_TG_ID)
        data = _make_data(reader)

        result = await mw(handler, cb, data)

        handler.assert_not_called()
        assert result is None

    async def test_cached_allowed_callback_skips_db(
        self,
        handler: AsyncMock,
        reader: AsyncMock,
    ) -> None:
        """Second CBQ within 60s hits _allowed cache — no DB."""
        reader.get_by_telegram_id.return_value = _make_manager()
        mw = _make_mw()

        cb1 = _make_callback(MANAGER_TG_ID)
        data1 = _make_data(reader)
        await mw(handler, cb1, data1)

        handler.reset_mock()
        reader.get_by_telegram_id.reset_mock()
        cb2 = _make_callback(MANAGER_TG_ID)
        data2: dict[str, Any] = {}
        await mw(handler, cb2, data2)

        handler.assert_called_once()
        reader.get_by_telegram_id.assert_not_awaited()
