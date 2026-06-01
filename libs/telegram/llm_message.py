"""Send free-form LLM/assistant text safely under a global HTML parse_mode.

The bot's default parse_mode is HTML (libs/providers/infra.py), but Claude/LLM
output is not valid Telegram HTML, so a raw send can 400 "can't parse entities".
Try HTML (keeps any valid formatting); on a parse error fall back to plain text.
"""

from __future__ import annotations

import structlog
from aiogram import Bot
from aiogram.enums import ParseMode
from aiogram.exceptions import TelegramBadRequest
from aiogram.types import InlineKeyboardMarkup, Message

logger = structlog.get_logger(__name__)


async def send_llm_text(
    bot: Bot,
    chat_id: int,
    text: str,
    *,
    reply_markup: InlineKeyboardMarkup | None = None,
) -> Message:
    try:
        return await bot.send_message(
            chat_id=chat_id,
            text=text,
            parse_mode=ParseMode.HTML,
            reply_markup=reply_markup,
        )
    except TelegramBadRequest as e:
        if "can't parse entities" not in str(e):
            # Other BadRequests ("too long", "chat not found") must propagate.
            # (A blocked bot raises TelegramForbiddenError, which never reaches here.)
            raise
        logger.info("llm_html_parse_fallback", chat_id=chat_id, error=str(e))
        return await bot.send_message(
            chat_id=chat_id,
            text=text,
            parse_mode=None,  # override the global HTML default → plain text
            reply_markup=reply_markup,
        )
