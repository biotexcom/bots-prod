"""Logging context middleware — binds user_id, update_type, flow_run_id.

Group updates additionally bind `chat_id` + `message_thread_id` (fix-1 F2-04)
so any incident in a doctor/lab room is greppable by its group and topic. DM
updates bind nothing extra — their log lines are unchanged.
"""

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

        chat = data.get("event_chat")
        extra: dict[str, Any] = {}
        if chat is not None and getattr(chat, "type", "private") != "private":
            # F2-04: group updates carry their group + topic so any incident
            # is greppable by its chat (logging.md §9 consistent keys). Both
            # keys come from aiogram's UserContextMiddleware, which runs before
            # every user middleware; the thread is set only inside a topic.
            extra["chat_id"] = chat.id
            extra["message_thread_id"] = data.get("event_thread_id")
        structlog.contextvars.bind_contextvars(
            user_id=user_id,
            update_type=update_type,
            flow_run_id=str(uuid4()),
            **extra,
        )
        try:
            return await handler(event, data)
        finally:
            structlog.contextvars.clear_contextvars()
