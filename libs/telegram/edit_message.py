"""Edit-only message update with safe error swallowing.

`TelegramNetworkError` is intentionally NOT caught: transient, propagates to
the outer fire-and-forget callback which logs via exc_info.

`TelegramForbiddenError` is intentionally NOT caught either — bot was blocked
by the user, surface to upstream so the global error path can mark the
trainee inactive and stop further sends.
"""

from __future__ import annotations

import structlog
from aiogram import Bot
from aiogram.exceptions import (
    TelegramBadRequest,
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
    """Edit an existing bot message. Log+return on recoverable errors.

    No fallback send. If the trainee deleted the message, the UI recovers on
    the next /start (which resets session + installs a fresh main message).
    Bot-blocked surfaces as TelegramForbiddenError to the caller — do not
    swallow it here, otherwise the trainee stays "active" forever.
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


async def edit_keyboard(
    bot: Bot,
    *,
    chat_id: int,
    message_id: int,
    reply_markup: InlineKeyboardMarkup | None,
) -> None:
    """Edit only the keyboard without touching message text.

    Uses edit_message_reply_markup — no text flicker.
    """
    try:
        await bot.edit_message_reply_markup(
            chat_id=chat_id,
            message_id=message_id,
            reply_markup=reply_markup,
        )
    except TelegramBadRequest as e:
        msg = str(e)
        if "message is not modified" in msg:
            logger.debug(
                "edit_keyboard_not_modified",
                chat_id=chat_id,
                message_id=message_id,
            )
            return
        logger.warning(
            "edit_keyboard_bad_request",
            chat_id=chat_id,
            message_id=message_id,
            error=msg,
        )
    except TelegramNotFound as e:
        logger.warning(
            "edit_keyboard_not_found",
            chat_id=chat_id,
            message_id=message_id,
            error=str(e),
        )
