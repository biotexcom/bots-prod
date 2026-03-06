"""Telegram error handling middleware — global error catch + notification."""

import asyncio
import contextlib
import traceback
from collections.abc import Awaitable, Callable
from typing import Any

import structlog
from aiogram import BaseMiddleware, Bot
from aiogram.exceptions import (
    TelegramBadRequest,
    TelegramForbiddenError,
    TelegramRetryAfter,
)
from aiogram.types import TelegramObject

from call_bot.config import Settings

logger = structlog.get_logger(__name__)

_MAX_TB_FRAMES = 5
_MAX_MSG_LEN = 4000  # Telegram message limit is 4096


def _format_error_message(
    exc: Exception,
    user_id: int | None,
) -> str:
    """Format error for topic notification."""
    tb_lines = traceback.format_exception(type(exc), exc, exc.__traceback__)
    tb_text = "".join(tb_lines[-_MAX_TB_FRAMES:])

    parts = [
        "⚠️ Unhandled error",
        "",
        f"User: {user_id}",
        f"{type(exc).__name__}: {exc}",
        "",
        "Traceback:",
        tb_text,
    ]
    text = "XX\nXX".join(parts)
    return text[:_MAX_MSG_LEN]


class TelegramErrorMiddleware(BaseMiddleware):
    """Global middleware: Telegram API errors + unhandled exception notification.

    - TelegramRetryAfter: sleep + 1 retry, then re-raise.
    - TelegramBadRequest "message is not modified": swallow.
    - TelegramForbiddenError: log warning, swallow.
    - Any other Exception: log, send to error topic, swallow (user sees no crash).
    """

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        try:
            return await handler(event, data)
        except TelegramRetryAfter as e:
            logger.warning("telegram_retry_after", retry_after=e.retry_after)
            await asyncio.sleep(e.retry_after)
            try:
                return await handler(event, data)
            except TelegramRetryAfter:
                logger.error("telegram_retry_after_twice", retry_after=e.retry_after)
                raise
        except TelegramBadRequest as e:
            if "message is not modified" in str(e):
                logger.debug("telegram_message_not_modified")
                return None
            raise
        except TelegramForbiddenError:
            logger.warning("telegram_user_blocked_bot")
            return None
        except Exception as exc:
            user = data.get("event_from_user")
            user_id: int | None = user.id if user else None
            logger.exception("unhandled_error", user_id=user_id)
            await self._notify_error_topic(exc, user_id, data)
            return None

    async def _notify_error_topic(
        self,
        exc: Exception,
        user_id: int | None,
        data: dict[str, Any],
    ) -> None:
        """Send error summary to error topic. Never raises."""
        with contextlib.suppress(Exception):
            container = data.get("dishka_container")
            if container is None:
                return
            settings: Settings = await container.get(Settings)
            if settings.owner_group_id is None or settings.error_topic_id is None:
                return
            bot: Bot | None = data.get("bot")
            if bot is None:
                return

            text = _format_error_message(exc, user_id)
            await bot.send_message(
                chat_id=settings.owner_group_id,
                message_thread_id=settings.error_topic_id,
                text=text,
            )
