"""ManagerAccessMiddleware — DB-driven access control for private chat.

- Unknown user    -> reply once (TTLCache 24h), then silent
- Deactivated     -> reply once (TTLCache 24h), then silent
- Active trainee  -> data["trainee"], pass to handler
"""

from collections.abc import Awaitable, Callable
from typing import Any

import structlog
from aiogram import BaseMiddleware
from aiogram.enums import ChatType
from aiogram.types import Message, TelegramObject
from cachetools import TTLCache
from dishka import AsyncContainer
from dishka.integrations.aiogram import CONTAINER_NAME

from call_bot.features.trainee.templates import ManagerTemplates
from call_bot.repositories.protocols import ManagerAuthChecker

logger = structlog.get_logger(__name__)

_DAY_SECONDS = 86400


class ManagerAccessMiddleware(BaseMiddleware):
    """Private chat access guard with one-time denial reply."""

    def __init__(self) -> None:
        self._denied: TTLCache[int, None] = TTLCache(
            maxsize=10_000,
            ttl=_DAY_SECONDS,
        )

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        if not isinstance(event, Message):
            return await handler(event, data)

        if event.chat.type != ChatType.PRIVATE:
            return await handler(event, data)

        user = event.from_user
        if user is None:
            return None

        container: AsyncContainer = data[CONTAINER_NAME]
        async with container() as request_container:
            reader = await request_container.get(ManagerAuthChecker)
            manager = await reader.get_by_telegram_id(user.id)

        if manager is None:
            if user.id not in self._denied:
                await event.answer(ManagerTemplates.no_access())
                self._denied[user.id] = None
                logger.info("access_denied", user_id=user.id, reason="not_found")
            return None

        if not manager.is_active:
            if user.id not in self._denied:
                await event.answer(ManagerTemplates.deactivated())
                self._denied[user.id] = None
                logger.info("access_denied", user_id=user.id, reason="deactivated")
            return None

        data["trainee"] = manager
        return await handler(event, data)
