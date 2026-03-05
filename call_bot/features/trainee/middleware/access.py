"""ManagerAccessMiddleware — DB-driven access control for private chat.

- Unknown user    -> reply once (TTLCache 24h), then silent
- Deactivated     -> reply once (TTLCache 24h), then silent
- Active trainee  -> data["trainee"], pass to handler

CallbackQuery handling:
- Denied user (in cache) -> popup alert, block
- Unknown user (not in cache) -> pass through (no DB query per middleware.md #6)
"""

from collections.abc import Awaitable, Callable
from typing import Any

import structlog
from aiogram import BaseMiddleware
from aiogram.enums import ChatType
from aiogram.types import CallbackQuery, Message, TelegramObject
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

    async def _deny(
        self, user_id: int, event: Message | CallbackQuery, text: str, reason: str
    ) -> None:
        """Send denial reply and cache the user.

        Message: one-time text reply (silent on repeat).
        CallbackQuery: always popup alert (cheap, no message clutter).
        """
        if isinstance(event, CallbackQuery):
            await event.answer(text, show_alert=True)
            if user_id not in self._denied:
                self._denied[user_id] = None
                logger.info("access_denied", user_id=user_id, reason=reason)
        elif user_id not in self._denied:
            await event.answer(text)
            self._denied[user_id] = None
            logger.info("access_denied", user_id=user_id, reason=reason)

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        # CallbackQuery: check only _denied cache (no DB), per middleware.md #6
        if isinstance(event, CallbackQuery):
            user = event.from_user
            if user is None:
                return None
            if user.id in self._denied:
                text = ManagerTemplates.no_access()
                await self._deny(user.id, event, text, "cached_denial")
                return None
            return await handler(event, data)

        if not isinstance(event, Message):
            return await handler(event, data)

        if event.chat.type != ChatType.PRIVATE:
            return await handler(event, data)

        assert event.from_user is not None
        user_id = event.from_user.id

        container: AsyncContainer = data[CONTAINER_NAME]
        async with container() as request_container:
            reader = await request_container.get(ManagerAuthChecker)
            manager = await reader.get_by_telegram_id(user_id)

        if manager is None:
            await self._deny(user_id, event, ManagerTemplates.no_access(), "not_found")
            return None

        if not manager.is_active:
            text = ManagerTemplates.deactivated()
            await self._deny(user_id, event, text, "deactivated")
            return None

        data["trainee"] = manager
        return await handler(event, data)
