"""Tests for libs.telegram.edit_message."""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest
from aiogram.exceptions import (
    TelegramBadRequest,
    TelegramForbiddenError,
    TelegramNetworkError,
    TelegramNotFound,
)

from libs.telegram import edit_message as edit_module
from libs.telegram.edit_message import edit_message

_MODULE = "libs.telegram.edit_message"


@pytest.fixture
def bot() -> AsyncMock:
    return AsyncMock()


async def test_edit_success(bot: AsyncMock) -> None:
    await edit_message(
        bot,
        chat_id=42,
        message_id=100,
        text="hello",
        reply_markup=None,
    )
    bot.edit_message_text.assert_awaited_once_with(
        "hello",
        chat_id=42,
        message_id=100,
        reply_markup=None,
        parse_mode="HTML",
    )


async def test_not_modified_logs_debug_and_returns(bot: AsyncMock) -> None:
    bot.edit_message_text.side_effect = TelegramBadRequest(
        method=None,
        message="message is not modified",  # type: ignore[arg-type]
    )
    with patch(f"{_MODULE}.logger") as mock_logger:
        await edit_message(
            bot,
            chat_id=42,
            message_id=100,
            text="x",
            reply_markup=None,
        )
    mock_logger.debug.assert_called_once()
    assert mock_logger.debug.call_args.args[0] == "edit_message_not_modified"
    mock_logger.warning.assert_not_called()


async def test_not_found_logs_warning_and_returns(bot: AsyncMock) -> None:
    bot.edit_message_text.side_effect = TelegramNotFound(
        method=None,
        message="not found",  # type: ignore[arg-type]
    )
    with patch(f"{_MODULE}.logger") as mock_logger:
        await edit_message(
            bot,
            chat_id=42,
            message_id=100,
            text="x",
            reply_markup=None,
        )
    mock_logger.warning.assert_called_once()
    assert mock_logger.warning.call_args.args[0] == "edit_message_not_found"


async def test_bad_request_other_logs_warning(bot: AsyncMock) -> None:
    bot.edit_message_text.side_effect = TelegramBadRequest(
        method=None,
        message="bad request: unknown",  # type: ignore[arg-type]
    )
    with patch(f"{_MODULE}.logger") as mock_logger:
        await edit_message(
            bot,
            chat_id=42,
            message_id=100,
            text="x",
            reply_markup=None,
        )
    mock_logger.warning.assert_called_once()
    assert mock_logger.warning.call_args.args[0] == "edit_message_bad_request"


async def test_forbidden_logs_warning(bot: AsyncMock) -> None:
    bot.edit_message_text.side_effect = TelegramForbiddenError(
        method=None,
        message="forbidden",  # type: ignore[arg-type]
    )
    with patch(f"{_MODULE}.logger") as mock_logger:
        await edit_message(
            bot,
            chat_id=42,
            message_id=100,
            text="x",
            reply_markup=None,
        )
    mock_logger.warning.assert_called_once()
    assert mock_logger.warning.call_args.args[0] == "edit_message_forbidden"


async def test_network_error_propagates(bot: AsyncMock) -> None:
    bot.edit_message_text.side_effect = TelegramNetworkError(
        method=None,
        message="timeout",  # type: ignore[arg-type]
    )
    with pytest.raises(TelegramNetworkError):
        await edit_message(
            bot,
            chat_id=42,
            message_id=100,
            text="x",
            reply_markup=None,
        )


async def test_topic_dead_clears_thread_id_when_session_provided(
    bot: AsyncMock,
) -> None:
    bot.edit_message_text.side_effect = TelegramBadRequest(
        method=None,
        message="Bad Request: TOPIC_DELETED",  # type: ignore[arg-type]
    )
    session = AsyncMock()
    with patch(f"{_MODULE}.logger") as mock_logger:
        await edit_message(
            bot,
            chat_id=42,
            message_id=100,
            text="x",
            reply_markup=None,
            session=session,
        )
    session.clear_thread_id.assert_awaited_once_with(42)
    mock_logger.warning.assert_called_once()
    assert mock_logger.warning.call_args.args[0] == "topic_dead"


async def test_topic_dead_without_session_falls_through_to_generic_bad_request(
    bot: AsyncMock,
) -> None:
    bot.edit_message_text.side_effect = TelegramBadRequest(
        method=None,
        message="Bad Request: MESSAGE_THREAD_INVALID",  # type: ignore[arg-type]
    )
    with patch(f"{_MODULE}.logger") as mock_logger:
        await edit_message(
            bot,
            chat_id=42,
            message_id=100,
            text="x",
            reply_markup=None,
        )
    mock_logger.warning.assert_called_once()
    assert mock_logger.warning.call_args.args[0] == "edit_message_bad_request"


def test_module_has_topic_dead_markers() -> None:
    assert "TOPIC_CLOSED" in edit_module._TOPIC_DEAD_MARKERS
    assert "TOPIC_DELETED" in edit_module._TOPIC_DEAD_MARKERS
    assert "MESSAGE_THREAD_INVALID" in edit_module._TOPIC_DEAD_MARKERS
    assert "THREAD_NOT_FOUND" in edit_module._TOPIC_DEAD_MARKERS
