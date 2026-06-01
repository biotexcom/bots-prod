"""send_llm_text — converts Markdown→HTML, splits >4096 into several messages
(full answer, never truncated, never overflows), graceful plain-text fallback."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

import pytest
from aiogram.enums import ParseMode
from aiogram.exceptions import TelegramBadRequest

from libs.telegram.llm_message import send_llm_text


def _bad_request(message: str) -> TelegramBadRequest:
    return TelegramBadRequest(method=MagicMock(), message=message)


def _bot_returning_new_message() -> AsyncMock:
    bot = AsyncMock()
    bot.send_message.side_effect = lambda **kw: MagicMock()
    return bot


async def test_short_text_sends_one_html_message() -> None:
    bot = _bot_returning_new_message()

    result = await send_llm_text(bot, 42, "plain note")

    assert len(result) == 1
    bot.send_message.assert_awaited_once()
    assert bot.send_message.await_args.kwargs["parse_mode"] == ParseMode.HTML


async def test_markdown_is_converted_to_html() -> None:
    bot = _bot_returning_new_message()

    await send_llm_text(bot, 42, "**жирный** и `кнопка`")

    sent = bot.send_message.await_args.kwargs["text"]
    assert sent == "<b>жирный</b> и <code>кнопка</code>"


async def test_long_text_split_into_several_messages_each_within_limit() -> None:
    bot = _bot_returning_new_message()
    long_text = "\n".join("строка " * 80 for _ in range(40))  # well over 4096

    result = await send_llm_text(bot, 42, long_text)

    assert len(result) >= 2
    for call in bot.send_message.await_args_list:
        assert len(call.kwargs["text"]) <= 4096


async def test_reply_markup_only_on_last_message() -> None:
    bot = _bot_returning_new_message()
    long_text = "\n".join("строка " * 80 for _ in range(40))
    kb = MagicMock()

    await send_llm_text(bot, 42, long_text, reply_markup=kb)

    calls = bot.send_message.await_args_list
    assert calls[-1].kwargs["reply_markup"] is kb
    for call in calls[:-1]:
        assert call.kwargs["reply_markup"] is None


async def test_parse_error_falls_back_to_plain_chunk() -> None:
    bot = AsyncMock()
    sent = MagicMock()
    bot.send_message.side_effect = [_bad_request("can't parse entities"), sent]

    result = await send_llm_text(bot, 42, "a < b")

    assert result == [sent]
    assert bot.send_message.await_count == 2
    assert bot.send_message.await_args_list[1].kwargs["parse_mode"] is None


async def test_non_parse_bad_request_reraised() -> None:
    bot = AsyncMock()
    bot.send_message.side_effect = _bad_request("chat not found")

    with pytest.raises(TelegramBadRequest):
        await send_llm_text(bot, 42, "hi")
