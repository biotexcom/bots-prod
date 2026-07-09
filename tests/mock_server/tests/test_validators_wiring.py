"""Validator wiring tests (Phase S8 Task 1.3).

Confirms the route layer raises 400 → TelegramBadRequest when production
code triggers a validation failure. PM-S8-1 mitigation.
"""

from __future__ import annotations

import pytest
from aiogram.exceptions import TelegramBadRequest
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from tests.mock_server import MockBot


@pytest.mark.asyncio
async def test_send_message_with_unclosed_html_tag_returns_400() -> None:
    async with MockBot() as mock:
        with pytest.raises(TelegramBadRequest, match="can't parse entities"):
            await mock.bot.send_message(chat_id=1, text="<b>oops", parse_mode="HTML")


@pytest.mark.asyncio
async def test_send_message_with_oversize_callback_data_returns_400() -> None:
    huge = "x" * 65
    kb = InlineKeyboardMarkup(
        inline_keyboard=[[InlineKeyboardButton(text="t", callback_data=huge)]]
    )
    async with MockBot() as mock:
        with pytest.raises(TelegramBadRequest, match="BUTTON_DATA_INVALID"):
            await mock.bot.send_message(chat_id=1, text="hi", reply_markup=kb)


@pytest.mark.asyncio
async def test_send_message_with_oversize_text_returns_400() -> None:
    async with MockBot() as mock:
        with pytest.raises(TelegramBadRequest, match="MESSAGE_TOO_LONG"):
            await mock.bot.send_message(chat_id=1, text="a" * 4097)


@pytest.mark.asyncio
async def test_send_message_with_valid_html_passes() -> None:
    async with MockBot() as mock:
        msg = await mock.bot.send_message(
            chat_id=1, text="<b>bold</b>", parse_mode="HTML"
        )
        assert msg.text == "<b>bold</b>"


@pytest.mark.asyncio
async def test_edit_message_text_with_unclosed_html_returns_400() -> None:
    async with MockBot() as mock:
        # First send something we can edit:
        sent = await mock.bot.send_message(chat_id=1, text="placeholder")
        with pytest.raises(TelegramBadRequest, match="can't parse entities"):
            await mock.bot.edit_message_text(
                chat_id=1,
                message_id=sent.message_id,
                text="<b>broken",
                parse_mode="HTML",
            )


@pytest.mark.asyncio
async def test_send_to_general_thread_1_returns_400() -> None:
    # F-2A-1: the real Bot API rejects message_thread_id=1 (General has no thread
    # id). The mock must too, or it false-greens a wrong-semantics General send.
    async with MockBot() as mock:
        with pytest.raises(TelegramBadRequest, match="message thread not found"):
            await mock.bot.send_message(chat_id=1, text="hi", message_thread_id=1)


@pytest.mark.asyncio
async def test_send_to_real_topic_thread_passes() -> None:
    # A real topic id (2+) is fine; None (omitted) is fine — only 1 is the myth.
    async with MockBot() as mock:
        msg = await mock.bot.send_message(chat_id=1, text="hi", message_thread_id=16)
        assert msg.message_thread_id == 16
        plain = await mock.bot.send_message(chat_id=1, text="general")
        assert plain.message_thread_id is None


@pytest.mark.asyncio
async def test_edit_message_reply_markup_oversize_callback_data_returns_400() -> None:
    huge = "x" * 65
    async with MockBot() as mock:
        sent = await mock.bot.send_message(chat_id=1, text="placeholder")
        kb = InlineKeyboardMarkup(
            inline_keyboard=[[InlineKeyboardButton(text="t", callback_data=huge)]]
        )
        with pytest.raises(TelegramBadRequest, match="BUTTON_DATA_INVALID"):
            await mock.bot.edit_message_reply_markup(
                chat_id=1, message_id=sent.message_id, reply_markup=kb
            )
