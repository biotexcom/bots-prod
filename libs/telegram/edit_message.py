"""Edit-only message update with safe error swallowing.

`TelegramNetworkError` is intentionally NOT caught: transient, propagates to
the outer fire-and-forget callback which logs via exc_info.
"""

from __future__ import annotations

import structlog
from aiogram import Bot
from aiogram.exceptions import (
    TelegramBadRequest,
    TelegramForbiddenError,
    TelegramNotFound,
)
from aiogram.types import InlineKeyboardMarkup

logger = structlog.get_logger(__name__)


async def edit_message(
    bot: Bot,
    *,
    chat_id: int,
    message_id: int,
    text: str,
    reply_markup: InlineKeyboardMarkup | None,
    parse_mode: str | None = "HTML",
) -> None:
    """Edit an existing bot message. If edit fails — log and return.

    No fallback send. If the trainee deleted the message or blocked the bot,
    the UI recovers on the next /start (which resets session + installs a
    fresh main message).
    """
    try:
        await bot.edit_message_text(
            text,
            chat_id=chat_id,
            message_id=message_id,
            reply_markup=reply_markup,
            parse_mode=parse_mode,
        )
    except TelegramBadRequest as e:
        msg = str(e)
        if "message is not modified" in msg:
            logger.debug(
                "edit_message_not_modified",
                chat_id=chat_id,
                message_id=message_id,
            )
            return
        logger.warning(
            "edit_message_bad_request",
            chat_id=chat_id,
            message_id=message_id,
            error=msg,
        )
    except TelegramNotFound as e:
        logger.warning(
            "edit_message_not_found",
            chat_id=chat_id,
            message_id=message_id,
            error=str(e),
        )
    except TelegramForbiddenError as e:
        logger.warning(
            "edit_message_forbidden",
            chat_id=chat_id,
            message_id=message_id,
            error=str(e),
        )
