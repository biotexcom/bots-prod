"""Tests for send_llm_text — HTML attempt with graceful plain-text fallback."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

import pytest
from aiogram.enums import ParseMode
from aiogram.exceptions import TelegramBadRequest

from libs.telegram.llm_message import send_llm_text


def _bad_request(message: str) -> TelegramBadRequest:
    return TelegramBadRequest(method=MagicMock(), message=message)


async def test_valid_text_sends_once_as_html() -> None:
    bot = AsyncMock()
    sent = MagicMock()
    bot.send_message.return_value = sent

    result = await send_llm_text(bot, 42, "plain note")

    assert result is sent
    bot.send_message.assert_awaited_once()
    kwargs = bot.send_message.await_args.kwargs
    assert kwargs["parse_mode"] == ParseMode.HTML


async def test_parse_error_falls_back_to_plain() -> None:
    bot = AsyncMock()
    sent = MagicMock()
    bot.send_message.side_effect = [
        _bad_request("Bad Request: can't parse entities: unexpected <"),
        sent,
    ]

    result = await send_llm_text(bot, 42, "a < b & c")

    assert result is sent
    assert bot.send_message.await_count == 2
    second = bot.send_message.await_args_list[1].kwargs
    assert second["parse_mode"] is None


async def test_other_bad_request_reraised_no_second_send() -> None:
    bot = AsyncMock()
    bot.send_message.side_effect = _bad_request("Bad Request: message is too long")

    with pytest.raises(TelegramBadRequest):
        await send_llm_text(bot, 42, "x" * 5000)

    assert bot.send_message.await_count == 1


async def test_reply_markup_passed_in_both_branches() -> None:
    bot = AsyncMock()
    sent = MagicMock()
    bot.send_message.side_effect = [
        _bad_request("can't parse entities"),
        sent,
    ]
    kb = MagicMock()

    await send_llm_text(bot, 42, "a < b", reply_markup=kb)

    for call in bot.send_message.await_args_list:
        assert call.kwargs["reply_markup"] is kb
