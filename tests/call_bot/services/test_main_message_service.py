"""Tests for MainMessageService (Phase S5b)."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

import pytest
from aiogram import Bot

from call_bot.repositories.redis_session import RedisTraineeSession
from call_bot.services.main_message_service import MainMessageService


@pytest.fixture
def session_mock() -> AsyncMock:
    s = AsyncMock(spec=RedisTraineeSession)
    s.get_active_tab = AsyncMock(return_value="obzvon")
    s.save_active_tab = AsyncMock()
    s.save_main_msg_id = AsyncMock()
    s.save_keyboard_anchor_msg_id = AsyncMock()
    s.get_keyboard_anchor_msg_id = AsyncMock(return_value=None)
    return s


@pytest.fixture
def bot_mock() -> MagicMock:
    b = MagicMock(spec=Bot)
    b.send_message = AsyncMock(
        return_value=MagicMock(message_id=999),
    )
    b.edit_message_text = AsyncMock()
    b.delete_message = AsyncMock()
    return b


async def test_render_main_when_tab_unchanged_does_not_resend_keyboard(
    session_mock: AsyncMock, bot_mock: MagicMock
) -> None:
    session_mock.get_active_tab = AsyncMock(return_value="obzvon")
    svc = MainMessageService(session_mock, bot_mock)

    await svc.render_main(
        123,
        active_tab="obzvon",
        main_msg_id=4242,
        content_text="x",
        content_kb=None,
    )

    bot_mock.edit_message_text.assert_awaited_once()
    bot_mock.send_message.assert_not_awaited()
    session_mock.save_active_tab.assert_not_awaited()


async def test_render_main_when_tab_changed_resends_anchor(
    session_mock: AsyncMock, bot_mock: MagicMock
) -> None:
    session_mock.get_active_tab = AsyncMock(return_value="obzvon")
    svc = MainMessageService(session_mock, bot_mock)

    await svc.render_main(
        123,
        active_tab="potential",
        main_msg_id=4242,
        content_text="x",
        content_kb=None,
    )

    bot_mock.edit_message_text.assert_awaited_once()
    bot_mock.send_message.assert_awaited_once()
    session_mock.save_active_tab.assert_awaited_once_with(123, "potential")
    session_mock.save_keyboard_anchor_msg_id.assert_awaited_once_with(123, 999)


async def test_render_main_tab_change_deletes_previous_anchor(
    session_mock: AsyncMock, bot_mock: MagicMock
) -> None:
    session_mock.get_active_tab = AsyncMock(return_value="obzvon")
    session_mock.get_keyboard_anchor_msg_id = AsyncMock(return_value=555)
    svc = MainMessageService(session_mock, bot_mock)

    await svc.render_main(
        123,
        active_tab="potential",
        main_msg_id=4242,
        content_text="x",
        content_kb=None,
    )

    bot_mock.delete_message.assert_awaited_once_with(123, 555)


async def test_install_initial_keyboard_sends_anchor_then_main(
    session_mock: AsyncMock, bot_mock: MagicMock
) -> None:
    session_mock.get_active_tab = AsyncMock(return_value=None)
    bot_mock.send_message.side_effect = [
        MagicMock(message_id=888),  # anchor
        MagicMock(message_id=999),  # main
    ]
    svc = MainMessageService(session_mock, bot_mock)

    msg_id = await svc.install_initial_keyboard(
        123, content_text="hello", content_kb=None
    )

    assert msg_id == 999
    assert bot_mock.send_message.await_count == 2
    session_mock.save_main_msg_id.assert_awaited_once_with(123, 999)
    session_mock.save_active_tab.assert_awaited_once_with(123, "obzvon")
    session_mock.save_keyboard_anchor_msg_id.assert_awaited_once_with(123, 888)


async def test_render_main_saves_new_active_tab(
    session_mock: AsyncMock, bot_mock: MagicMock
) -> None:
    session_mock.get_active_tab = AsyncMock(return_value=None)
    svc = MainMessageService(session_mock, bot_mock)

    await svc.render_main(
        123,
        active_tab="potential",
        main_msg_id=1,
        content_text="x",
        content_kb=None,
    )

    session_mock.save_active_tab.assert_awaited_once_with(123, "potential")


async def test_anchor_delete_suppresses_telegram_badrequest(
    session_mock: AsyncMock, bot_mock: MagicMock
) -> None:
    from aiogram.exceptions import TelegramBadRequest

    session_mock.get_active_tab = AsyncMock(return_value="obzvon")
    session_mock.get_keyboard_anchor_msg_id = AsyncMock(return_value=555)
    bot_mock.delete_message.side_effect = TelegramBadRequest(
        method=MagicMock(), message="message to delete not found"
    )
    svc = MainMessageService(session_mock, bot_mock)

    await svc.render_main(
        123,
        active_tab="potential",
        main_msg_id=1,
        content_text="x",
        content_kb=None,
    )
    # Did not raise. New anchor still saved.
    session_mock.save_keyboard_anchor_msg_id.assert_awaited()
