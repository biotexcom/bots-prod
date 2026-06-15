"""Chunked deletion of bot messages with safe error swallowing.

`bot.delete_messages` caps at 100 ids per call (Bot API ≥ 6.7). A stale/already-
gone message raises TelegramBadRequest/TelegramNotFound — swallowed (debug log).
`TelegramForbiddenError` is intentionally NOT caught: bot-blocked surfaces to the
global error path so the trainee can be marked inactive."""

from __future__ import annotations

from itertools import batched

import structlog
from aiogram import Bot
from aiogram.exceptions import TelegramBadRequest, TelegramNotFound

logger = structlog.get_logger(__name__)

# Bot API deleteMessages cap.
_DELETE_CHUNK = 100


async def delete_messages_chunked(
    bot: Bot, chat_id: int, message_ids: list[int]
) -> None:
    for chunk in batched(message_ids, _DELETE_CHUNK, strict=False):
        try:
            await bot.delete_messages(chat_id, list(chunk))
        except (TelegramBadRequest, TelegramNotFound) as e:
            logger.debug(
                "delete_messages_chunk_suppressed",
                chat_id=chat_id,
                chunk_size=len(chunk),
                error=str(e),
            )
