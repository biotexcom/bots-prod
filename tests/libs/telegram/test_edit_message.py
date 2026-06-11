"""Tests for libs.telegram.edit_message."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from aiogram.exceptions import (
    TelegramBadRequest,
    TelegramForbiddenError,
    TelegramNetworkError,
    TelegramNotFound,
)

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
        method=MagicMock(),
        message="message is not modified",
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
        method=MagicMock(),
        message="not found",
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
        method=MagicMock(),
        message="bad request: unknown",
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


async def test_forbidden_propagates_for_global_handler(bot: AsyncMock) -> None:
    """PM-S5c-5: bot-blocked must surface — do NOT swallow at edit_message."""
    bot.edit_message_text.side_effect = TelegramForbiddenError(
        method=MagicMock(),
        message="forbidden",
    )
    with pytest.raises(TelegramForbiddenError):
        await edit_message(
            bot,
            chat_id=42,
            message_id=100,
            text="x",
            reply_markup=None,
        )


async def test_network_error_propagates(bot: AsyncMock) -> None:
    bot.edit_message_text.side_effect = TelegramNetworkError(
        method=MagicMock(),
        message="timeout",
    )
    with pytest.raises(TelegramNetworkError):
        await edit_message(
            bot,
            chat_id=42,
            message_id=100,
            text="x",
            reply_markup=None,
        )
