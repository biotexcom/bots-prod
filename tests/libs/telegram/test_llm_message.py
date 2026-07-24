"""send_llm_text — converts Markdown→HTML, splits >4096 into several messages
(full answer, never truncated, never overflows), graceful plain-text fallback."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

import pytest
from aiogram.enums import ParseMode
from aiogram.exceptions import TelegramBadRequest

from libs.telegram.llm_message import (
    _TELEGRAM_MAX_LEN,
    _split_source_for_telegram,
    send_llm_text,
)
from libs.telegram.markdown_html import md_to_telegram_html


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


async def test_send_llm_text_thread_id() -> None:
    # Task 1 (1d): every chunk of a split answer lands in the topic thread.
    bot = _bot_returning_new_message()
    long_text = "\n".join("строка " * 80 for _ in range(40))  # well over 4096

    await send_llm_text(bot, 42, long_text, message_thread_id=555)

    calls = bot.send_message.await_args_list
    assert len(calls) >= 2
    for call in calls:
        assert call.kwargs["message_thread_id"] == 555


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


async def test_reply_parameters_only_on_first_message() -> None:
    # F2-12: the anchored reply opens where the quoted message is — the FIRST
    # chunk carries it, the keyboard still closes on the last.
    bot = _bot_returning_new_message()
    long_text = "\n".join("строка " * 80 for _ in range(40))
    rp = MagicMock()

    await send_llm_text(bot, 42, long_text, reply_parameters=rp)

    calls = bot.send_message.await_args_list
    assert len(calls) >= 2
    assert calls[0].kwargs["reply_parameters"] is rp
    for call in calls[1:]:
        assert call.kwargs["reply_parameters"] is None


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


def test_single_overlong_line_hard_split_respects_conversion_length() -> None:
    # A newline-free line over the limit takes the char-level hard-split path.
    # Every char here escapes to "&lt;" (4 chars), so the split MUST measure the
    # CONVERTED length, not the raw char count — otherwise each piece would
    # overflow once escaped. Pieces are lossless and each fits after conversion.
    line = "<" * (_TELEGRAM_MAX_LEN * 2)  # no "\n" -> forces _hard_split_line

    chunks = _split_source_for_telegram(line)

    assert len(chunks) >= 2
    assert "".join(chunks) == line  # nothing dropped, nothing duplicated
    for chunk in chunks:
        assert len(md_to_telegram_html(chunk)) <= _TELEGRAM_MAX_LEN


def test_hard_split_packs_each_piece_to_the_largest_fitting_prefix() -> None:
    # Plain (non-escaping) chars: conversion length == raw length, so every piece
    # except the last must sit exactly at the limit — proves the binary search
    # finds the LARGEST fitting prefix (kills off-by-one / `hi = mid` mutations).
    line = "ц" * (_TELEGRAM_MAX_LEN * 2 + 137)

    chunks = _split_source_for_telegram(line)

    assert "".join(chunks) == line
    for chunk in chunks[:-1]:
        assert len(chunk) == _TELEGRAM_MAX_LEN
    assert 0 < len(chunks[-1]) <= _TELEGRAM_MAX_LEN


async def test_send_long_unbroken_line_delivered_in_full_across_messages() -> None:
    # Public-path coverage of the single-overlong-line branch in
    # _split_source_for_telegram (no newline to split on).
    bot = _bot_returning_new_message()
    line = "слово" * 2000  # ~10k chars, no newline

    result = await send_llm_text(bot, 42, line)

    assert len(result) >= 2
    for call in bot.send_message.await_args_list:
        assert len(call.kwargs["text"]) <= _TELEGRAM_MAX_LEN


def test_newline_accumulation_path_is_lossless() -> None:
    # Two lines that each fit alone but not when joined: the loop flushes the
    # first and carries the second, which the FINAL flush must emit. Splits
    # happen only at newline boundaries, so "\n".join rebuilds the original.
    # Kills the final-flush-removal mutant that silently drops the last line.
    line1 = "a" * 3000
    line2 = "b" * 3000
    text = f"{line1}\n{line2}"

    chunks = _split_source_for_telegram(text)

    assert len(chunks) == 2
    assert "\n".join(chunks) == text  # nothing dropped


def test_exact_limit_one_chunk_one_over_splits() -> None:
    # Pins the 4096 boundary contract: a text whose conversion is exactly the
    # limit stays one message; one char over must split.
    assert len(_split_source_for_telegram("a" * _TELEGRAM_MAX_LEN)) == 1
    assert len(_split_source_for_telegram("a" * (_TELEGRAM_MAX_LEN + 1))) == 2


async def test_reply_markup_only_on_last_message_under_hard_split() -> None:
    # The reply_markup-on-last contract must also hold when a single overlong
    # line is char-hard-split (the production case: a one-line normalized note
    # carrying Confirm/Edit/Cancel buttons).
    bot = _bot_returning_new_message()
    line = "<" * (_TELEGRAM_MAX_LEN * 2)  # newline-free -> hard-split path
    kb = MagicMock()

    await send_llm_text(bot, 42, line, reply_markup=kb)

    calls = bot.send_message.await_args_list
    assert len(calls) >= 2
    assert calls[-1].kwargs["reply_markup"] is kb
    for call in calls[:-1]:
        assert call.kwargs["reply_markup"] is None
