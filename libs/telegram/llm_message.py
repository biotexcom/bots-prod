"""Send free-form LLM/assistant text under the global HTML parse_mode.

The model emits Markdown; md_to_telegram_html turns it into valid Telegram
HTML (escape-first, only our tags). An over-4096 answer is split on line
boundaries into several messages so the FULL answer is delivered, never
truncated and never overflowing the 4096 limit. The plain-text fallback
(parse error) is defence-in-depth — now rarely reachable.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import structlog
from aiogram import Bot
from aiogram.enums import ParseMode
from aiogram.exceptions import TelegramBadRequest
from aiogram.types import InlineKeyboardMarkup, Message

from libs.telegram.markdown_html import md_to_telegram_html

if TYPE_CHECKING:
    from libs.telegram.group_sender import GroupSender

logger = structlog.get_logger(__name__)

# Telegram hard limit on a single message body (chars after entity parsing).
_TELEGRAM_MAX_LEN: int = 4096


def _hard_split_line(line: str) -> list[str]:
    """Split a single line whose HTML conversion exceeds the limit into
    char-prefix pieces that each fit. Last-resort path (a >4096-char line with
    no newline). Binary-search the largest fitting prefix per piece."""
    pieces: list[str] = []
    remaining = line
    while remaining:
        lo, hi, best = 1, len(remaining), 1
        while lo <= hi:
            mid = (lo + hi) // 2
            if len(md_to_telegram_html(remaining[:mid])) <= _TELEGRAM_MAX_LEN:
                best, lo = mid, mid + 1
            else:
                hi = mid - 1
        pieces.append(remaining[:best])
        remaining = remaining[best:]
    return pieces


def _split_source_for_telegram(text: str) -> list[str]:
    """Split raw Markdown into chunks whose HTML conversion each fits 4096.

    Splits on newline boundaries only — emphasis spans never cross a newline
    (the converter forbids it), so a chunk boundary never breaks a tag. A
    single over-long line is hard-split by characters.
    """
    if len(md_to_telegram_html(text)) <= _TELEGRAM_MAX_LEN:
        return [text]

    chunks: list[str] = []
    current = ""
    for line in text.split("\n"):
        candidate = f"{current}\n{line}" if current else line
        if len(md_to_telegram_html(candidate)) <= _TELEGRAM_MAX_LEN:
            current = candidate
            continue
        if current:
            chunks.append(current)
            current = ""
        if len(md_to_telegram_html(line)) <= _TELEGRAM_MAX_LEN:
            current = line
        else:
            chunks.extend(_hard_split_line(line))
    if current:
        chunks.append(current)
    return chunks


async def _send_one(
    bot: Bot,
    chat_id: int,
    chunk: str,
    reply_markup: InlineKeyboardMarkup | None,
    message_thread_id: int | None,
    sender: GroupSender | None = None,
) -> Message:
    html_body = md_to_telegram_html(chunk)
    if sender is not None:
        # GROUP traffic rides the ONE flood-aware gateway (fix-1 F2-21). Group
        # topics always carry a thread id — General uses the sentinel the
        # sender itself translates.
        assert message_thread_id is not None
        try:
            return await sender.send_message(
                chat_id,
                message_thread_id=message_thread_id,
                text=html_body,
                parse_mode=ParseMode.HTML,
                reply_markup=reply_markup,
            )
        except TelegramBadRequest as e:
            if "can't parse entities" not in str(e):
                raise
            logger.info("llm_html_parse_fallback", chat_id=chat_id, error=str(e))
            return await sender.send_message(
                chat_id,
                message_thread_id=message_thread_id,
                text=chunk,  # raw markdown, readable
                parse_mode=None,
                reply_markup=reply_markup,
            )
    try:
        return await bot.send_message(
            chat_id=chat_id,
            text=html_body,
            parse_mode=ParseMode.HTML,
            reply_markup=reply_markup,
            message_thread_id=message_thread_id,
        )
    except TelegramBadRequest as e:
        if "can't parse entities" not in str(e):
            # "too long" cannot happen — each chunk's CONVERTED html is ≤4096
            # and the raw fallback body is never longer than its html (escaping
            # only expands); "chat not found" and the rest must propagate.
            raise
        logger.info("llm_html_parse_fallback", chat_id=chat_id, error=str(e))
        return await bot.send_message(
            chat_id=chat_id,
            text=chunk,  # raw markdown, readable; override the global HTML default
            parse_mode=None,
            reply_markup=reply_markup,
            message_thread_id=message_thread_id,
        )


async def send_llm_text(
    bot: Bot,
    chat_id: int,
    text: str,
    *,
    reply_markup: InlineKeyboardMarkup | None = None,
    message_thread_id: int | None = None,
    sender: GroupSender | None = None,
) -> list[Message]:
    """Send `text` (LLM Markdown) as one or more HTML messages. Returns every
    sent Message in order. `reply_markup` is attached to the LAST message only;
    `message_thread_id` (group-topic dialogs) rides EVERY chunk. `sender` set
    (GROUP traffic, fix-1 F2-21) routes every chunk through the flood-aware
    gateway instead of `bot`; DM callers omit it."""
    chunks = _split_source_for_telegram(text)
    last_index = len(chunks) - 1
    return [
        await _send_one(
            bot,
            chat_id,
            chunk,
            reply_markup if index == last_index else None,
            message_thread_id,
            sender,
        )
        for index, chunk in enumerate(chunks)
    ]
