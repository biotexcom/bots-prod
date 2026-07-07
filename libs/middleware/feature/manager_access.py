"""ManagerAccessMiddleware — DB-driven access control for private chat.

- Unknown user    -> reply once (TTLCache 24h), then silent
- Deactivated     -> reply once (TTLCache 24h), then silent
- Wrong role      -> reply once (TTLCache 24h), then silent
- Active manager  -> data[data_key], pass to handler

Both Message and CallbackQuery share one path: denied cache -> CachedManagerLookup
(shared 60s positive+negative cache, DB on miss) -> active/role checks -> deny/allow.
Deactivation handler adds user to _denied directly via deny_user().
"""

from collections.abc import Awaitable, Callable
from typing import Any

import structlog
from aiogram import BaseMiddleware
from aiogram.enums import ChatType
from aiogram.types import CallbackQuery, Message, TelegramObject
from cachetools import TTLCache
from dishka.integrations.aiogram import CONTAINER_NAME

from libs.models.enums import ManagerRole
from libs.telegram.manager_lookup import CachedManagerLookup
from libs.telegram.service_messages import SERVICE_CONTENT_TYPES

logger = structlog.get_logger(__name__)

_DAY_SECONDS = 86400

type TextFactory = Callable[[], str]


class ManagerAccessMiddleware(BaseMiddleware):
    """Private chat access guard with one-time denial reply."""

    __slots__ = (
        "_allowed_roles",
        "_data_key",
        "_deactivated_text",
        "_denied",
        "_lookup",
        "_no_access_text",
    )

    def __init__(
        self,
        no_access_text: TextFactory,
        deactivated_text: TextFactory,
        allowed_roles: frozenset[ManagerRole] | None = None,
        data_key: str = "manager",
    ) -> None:
        self._no_access_text = no_access_text
        self._deactivated_text = deactivated_text
        self._allowed_roles = allowed_roles
        self._data_key = data_key
        self._denied: TTLCache[int, None] = TTLCache(
            maxsize=10_000,
            ttl=_DAY_SECONDS,
        )
        self._lookup = CachedManagerLookup()

    async def _deny(
        self, user_id: int, event: Message | CallbackQuery, text: str, reason: str
    ) -> None:
        """Send denial reply and cache the user.

        Message: one-time text reply (silent on repeat).
        CallbackQuery: always popup alert (cheap, no message clutter).
        """
        if isinstance(event, CallbackQuery):
            await event.answer(text, show_alert=False)
            if user_id not in self._denied:
                self._denied[user_id] = None
                logger.info("access_denied", user_id=user_id, reason=reason)
        elif user_id not in self._denied:
            await event.answer(text)
            self._denied[user_id] = None
            logger.info("access_denied", user_id=user_id, reason=reason)

    async def _check_access(
        self,
        user_id: int,
        event: Message | CallbackQuery,
        data: dict[str, Any],
    ) -> bool:
        """Unified access check for both Message and CallbackQuery.

        Returns True if access granted (data[data_key] set), False if denied.
        """
        if user_id in self._denied:
            await self._deny(user_id, event, self._no_access_text(), "cached_denial")
            return False

        # `data.get` (not subscript): on a cache hit the lookup never touches
        # the container, so a cached user resolves even when CONTAINER_NAME is
        # absent (preserves the old `_allowed` fast-path).
        container = data.get(CONTAINER_NAME)
        manager = await self._lookup.get(user_id, container)

        if manager is None:
            await self._deny(user_id, event, self._no_access_text(), "not_found")
            return False

        if not manager.is_active:
            await self._deny(user_id, event, self._deactivated_text(), "deactivated")
            return False

        if self._allowed_roles is not None and manager.role not in self._allowed_roles:
            await self._deny(user_id, event, self._no_access_text(), "wrong_role")
            return False

        data[self._data_key] = manager
        # 100% behavioural capture: every downstream event of this update is
        # attributable to the manager. The lookup already happened above — no
        # extra DB call. Cleared by LoggingContextMiddleware's clear_contextvars.
        structlog.contextvars.bind_contextvars(
            manager_id=user_id,
            manager=manager.pseudonym,
        )
        return True

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        if isinstance(event, CallbackQuery):
            user = event.from_user
            if user is None:
                return None
            if await self._check_access(user.id, event, data):
                return await handler(event, data)
            return None

        if not isinstance(event, Message):
            return await handler(event, data)

        if event.content_type in SERVICE_CONTENT_TYPES:
            return await handler(event, data)

        if event.chat.type != ChatType.PRIVATE:
            return await handler(event, data)

        assert event.from_user is not None
        if await self._check_access(event.from_user.id, event, data):
            return await handler(event, data)
        return None
