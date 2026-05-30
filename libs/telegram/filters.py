"""Generic aiogram filters shared across features."""

from __future__ import annotations

from typing import Any

from aiogram.enums import ChatType
from aiogram.filters import BaseFilter
from aiogram.types import CallbackQuery, InaccessibleMessage, Message
from dishka.integrations.aiogram import CONTAINER_NAME

from libs.telegram.manager_lookup import CachedManagerLookup


class PrivateChatFilter(BaseFilter):
    """Pass events only when they originate from a 1-on-1 private chat.

    Handles both `Message` and `CallbackQuery`. `InaccessibleMessage` (the
    "message deleted" stub) and missing `callback.message` both return False —
    we can't read `chat.type` safely, and defaulting to "reject" is the correct
    fail-closed posture for middleware.
    """

    __slots__ = ()

    async def __call__(self, event: Message | CallbackQuery) -> bool:
        if isinstance(event, CallbackQuery):
            msg = event.message
            if msg is None or isinstance(msg, InaccessibleMessage):
                return False
            return msg.chat.type == ChatType.PRIVATE
        return event.chat.type == ChatType.PRIVATE


class NotManagerFilter(BaseFilter):
    """Pass ONLY for users who are NOT registered managers (public surface).

    `from_user is None` (anonymous / channel-as-sender) → False (don't enter
    intake, don't crash). Any known manager — active OR deactivated — → False
    so the existing gated routers handle them (no "нет доступа"). Backed by the
    shared `CachedManagerLookup`; the ~60s staleness window is accepted.
    """

    __slots__ = ("_lookup",)

    def __init__(self) -> None:
        self._lookup = CachedManagerLookup()

    async def __call__(self, event: Message | CallbackQuery, **data: Any) -> bool:
        user = event.from_user
        if user is None:
            return False
        container = data.get(CONTAINER_NAME)
        if container is None:
            return False
        manager = await self._lookup.get(user.id, container)
        return manager is None
