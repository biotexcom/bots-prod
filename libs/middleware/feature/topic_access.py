"""TopicAccessMiddleware — restricts forum topic to allowed roles only."""

from collections.abc import Awaitable, Callable
from typing import Any

import structlog
from aiogram import BaseMiddleware
from aiogram.types import CallbackQuery, Message, TelegramObject
from cachetools import TTLCache
from dishka import AsyncContainer
from dishka.integrations.aiogram import CONTAINER_NAME

from libs.common.schedule_delete import schedule_delete
from libs.models.enums import ManagerRole
from libs.repositories.protocols import ManagerAuthChecker

logger = structlog.get_logger(__name__)

_DAY_SECONDS = 86400

type TextFactory = Callable[[], str]


class TopicAccessMiddleware(BaseMiddleware):
    """Restricts handler execution to allowed roles in the configured forum topic.

    - Wrong chat/thread -> silently skip (return None, don't call handler)
    - Denied Message -> reply "no access" + schedule_delete both messages
    - Denied CallbackQuery -> popup alert "no access"
    - Allowed -> call handler normally
    """

    __slots__ = (
        "_allowed",
        "_allowed_roles",
        "_denied",
        "_group_id",
        "_no_access_text",
        "_thread_id",
    )

    def __init__(
        self,
        group_id: int,
        thread_id: int,
        allowed_roles: frozenset[ManagerRole],
        no_access_text: TextFactory,
    ) -> None:
        self._group_id = group_id
        self._thread_id = thread_id
        self._allowed_roles = allowed_roles
        self._no_access_text = no_access_text
        self._denied: TTLCache[int, None] = TTLCache(
            maxsize=10_000,
            ttl=_DAY_SECONDS,
        )
        self._allowed: TTLCache[int, None] = TTLCache(maxsize=1_000, ttl=60)

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        # Extract chat_id and thread_id depending on event type
        chat_id: int | None
        thread_id: int | None
        user_id: int | None
        if isinstance(event, Message):
            chat_id = event.chat.id
            thread_id = event.message_thread_id
            user_id = event.from_user.id if event.from_user else None
        elif isinstance(event, CallbackQuery):
            msg = event.message
            if msg is None or not isinstance(msg, Message):
                return None
            chat_id = msg.chat.id
            thread_id = msg.message_thread_id
            user_id = event.from_user.id if event.from_user else None
        else:
            return None

        # Not our topic -> skip silently
        if chat_id != self._group_id:
            return None
        if thread_id != self._thread_id:
            return None

        # Check allowed role via DB (cached denial for non-allowed)
        if user_id is None:
            return None

        if user_id in self._denied:
            if isinstance(event, CallbackQuery):
                await event.answer(self._no_access_text(), show_alert=True)
            return None

        if user_id in self._allowed:
            return await handler(event, data)

        container: AsyncContainer = data[CONTAINER_NAME]
        async with container() as request_container:
            reader = await request_container.get(ManagerAuthChecker)
            manager = await reader.get_by_telegram_id(user_id)

        is_allowed = (
            manager is not None
            and manager.role in self._allowed_roles
            and manager.is_active
        )

        if not is_allowed:
            if isinstance(event, CallbackQuery):
                await event.answer(self._no_access_text(), show_alert=True)
            elif isinstance(event, Message):
                reply = await event.answer(self._no_access_text())
                assert event.bot is not None
                schedule_delete(
                    event.bot,
                    event.chat.id,
                    [event.message_id, reply.message_id],
                )
            self._denied[user_id] = None
            logger.info("topic_access_denied", user_id=user_id)
            return None

        self._allowed[user_id] = None
        return await handler(event, data)
