"""Telegram error handling middleware — global error catch."""

import asyncio
from collections.abc import Awaitable, Callable
from typing import Any

import structlog
from aiogram import BaseMiddleware
from aiogram.exceptions import (
    TelegramBadRequest,
    TelegramForbiddenError,
    TelegramRetryAfter,
)
from aiogram.types import TelegramObject

logger = structlog.get_logger(__name__)


class TelegramErrorMiddleware(BaseMiddleware):
    """Global middleware: Telegram API errors + unhandled exception logging.

    - TelegramRetryAfter: sleep + 1 retry, then re-raise.
    - TelegramBadRequest "message is not modified": swallow.
    - TelegramForbiddenError: log warning, swallow.
    - Any other Exception: log via logger.exception (Sentry captures), swallow.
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
            msg = str(e)
            if "message is not modified" in msg:
                logger.debug("telegram_message_not_modified")
                return None
            if "query is too old" in msg:
                logger.debug("stale_callback_query_ignored")
                return None
            raise
        except TelegramForbiddenError:
            logger.warning("telegram_user_blocked_bot")
            return None
        except Exception:
            user = data.get("event_from_user")
            user_id: int | None = user.id if user else None
            logger.exception("unhandled_error", user_id=user_id)
            return None
