"""Edit-only message update with topic-dead recovery.

When Telegram returns TOPIC_CLOSED / TOPIC_DELETED / MESSAGE_THREAD_INVALID /
THREAD_NOT_FOUND we call `session.clear_thread_id(tid)` if a session was passed,
so the next trainee action recreates the topic.

TelegramNetworkError is intentionally NOT caught: transient, propagates to the
outer fire-and-forget callback which logs via exc_info.
"""

from __future__ import annotations

from typing import Protocol

import structlog
from aiogram import Bot
from aiogram.exceptions import (
    TelegramBadRequest,
    TelegramForbiddenError,
    TelegramNotFound,
)
from aiogram.types import InlineKeyboardMarkup

logger = structlog.get_logger(__name__)


class ThreadCleaner(Protocol):
    async def clear_thread_id(self, tid: int) -> None: ...


_TOPIC_DEAD_MARKERS = (
    "TOPIC_CLOSED",
    "TOPIC_DELETED",
    "MESSAGE_THREAD_INVALID",
    "THREAD_NOT_FOUND",
)


async def edit_message(
    bot: Bot,
    *,
    chat_id: int,
    message_id: int,
    text: str,
    reply_markup: InlineKeyboardMarkup | None,
    session: ThreadCleaner | None = None,
    parse_mode: str | None = "HTML",
) -> None:
    """Edit an existing bot message. If edit fails — log and return.

    No fallback send. If the trainee deleted the message or blocked the bot,
    the UI recovers on the next /start (which resets session + re-sends
    onboarding). On topic-dead errors, clear_thread_id is called on the
    optional session so the next action recreates the topic.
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
        # aiogram 3.x has no dedicated subclass for "message is not modified";
        # detect via substring and log at debug to avoid TelegramErrorHandler spam.
        if "message is not modified" in msg:
            logger.debug(
                "edit_message_not_modified",
                chat_id=chat_id,
                message_id=message_id,
            )
            return
        if session is not None and any(
            marker in msg for marker in _TOPIC_DEAD_MARKERS
        ):
            logger.warning(
                "topic_dead",
                chat_id=chat_id,
                message_id=message_id,
                error=msg,
            )
            await session.clear_thread_id(chat_id)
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
