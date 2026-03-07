"""Telegram error handling middleware — global error catch + notification."""

import asyncio
import contextlib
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

from call_bot.common.notify_error import format_error_message, notify_error_topic
from call_bot.config import Settings

logger = structlog.get_logger(__name__)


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
            await self._notify(exc, user_id, data)
            return None

    @staticmethod
    async def _notify(
        exc: Exception, user_id: int | None, data: dict[str, Any]
    ) -> None:
        """Resolve bot/settings from middleware data and notify."""
        with contextlib.suppress(Exception):
            container = data.get("dishka_container")
            if container is None:
                return
            settings: Settings = await container.get(Settings)
            bot: Bot | None = data.get("bot")
            if bot is None:
                return
            text = format_error_message(exc, user_id)
            await notify_error_topic(bot, settings, text)
