"""TopicAccessMiddleware — restricts forum topic to owner only."""

from collections.abc import Awaitable, Callable
from typing import Any

import structlog
from aiogram import BaseMiddleware
from aiogram.types import CallbackQuery, Message, TelegramObject
from cachetools import TTLCache
from dishka import AsyncContainer
from dishka.integrations.aiogram import CONTAINER_NAME

from call_bot.common.schedule_delete import schedule_delete
from call_bot.config import get_settings
from call_bot.features.topic.templates import TopicTemplates
from call_bot.models.enums import ManagerRole
from call_bot.repositories.protocols import ManagerAuthChecker

logger = structlog.get_logger(__name__)

_DAY_SECONDS = 86400


class TopicAccessMiddleware(BaseMiddleware):
    """Restricts handler execution to owner in the configured forum topic.

    - Wrong chat/thread -> silently skip (return None, don't call handler)
    - Non-owner Message -> reply "no access" + schedule_delete both messages
    - Non-owner CallbackQuery -> popup alert "no access"
    - Owner -> call handler normally
    """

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
        settings = get_settings()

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
        if chat_id != settings.owner_group_id:
            return None
        if thread_id != settings.owner_thread_id:
            return None

        # Check owner role via DB (cached denial for non-owners)
        if user_id is None:
            return None

        if user_id in self._denied:
            if isinstance(event, CallbackQuery):
                await event.answer(TopicTemplates.no_access(), show_alert=True)
            return None

        container: AsyncContainer = data[CONTAINER_NAME]
        async with container() as request_container:
            reader = await request_container.get(ManagerAuthChecker)
            manager = await reader.get_by_telegram_id(user_id)

        is_owner = (
            manager is not None
            and manager.role == ManagerRole.OWNER
            and manager.is_active
        )

        if not is_owner:
            if isinstance(event, CallbackQuery):
                await event.answer(TopicTemplates.no_access(), show_alert=True)
            elif isinstance(event, Message):
                reply = await event.answer(TopicTemplates.no_access())
                assert event.bot is not None
                schedule_delete(
                    event.bot,
                    event.chat.id,
                    [event.message_id, reply.message_id],
                )
            self._denied[user_id] = None
            logger.info("topic_access_denied", user_id=user_id)
            return None

        return await handler(event, data)
