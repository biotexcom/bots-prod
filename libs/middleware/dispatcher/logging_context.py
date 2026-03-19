"""Logging context middleware — binds user_id and update_type to structlog."""

from collections.abc import Awaitable, Callable
from typing import Any

import structlog
from aiogram import BaseMiddleware
from aiogram.types import TelegramObject, Update

logger = structlog.get_logger(__name__)


class LoggingContextMiddleware(BaseMiddleware):
    """Bind user_id and update_type to structlog contextvars on every update."""

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        structlog.contextvars.clear_contextvars()

        user = data.get("event_from_user")
        user_id: int | None = user.id if user else None
        update_type: str = "unknown"
        if isinstance(event, Update):
            update_type = event.event_type

        structlog.contextvars.bind_contextvars(
            user_id=user_id,
            update_type=update_type,
        )
        try:
            return await handler(event, data)
        finally:
            structlog.contextvars.clear_contextvars()
