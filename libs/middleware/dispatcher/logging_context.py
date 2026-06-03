"""Logging context middleware — binds user_id, update_type, flow_run_id."""

from collections.abc import Awaitable, Callable
from typing import Any
from uuid import uuid4

import structlog
from aiogram import BaseMiddleware
from aiogram.types import TelegramObject, Update

logger = structlog.get_logger(__name__)


class LoggingContextMiddleware(BaseMiddleware):
    """Bind user_id, update_type and a per-update flow_run_id on every update."""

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
            flow_run_id=str(uuid4()),
        )
        try:
            return await handler(event, data)
        finally:
            structlog.contextvars.clear_contextvars()
