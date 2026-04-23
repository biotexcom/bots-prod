"""Generic aiogram filters shared across features."""

from __future__ import annotations

from aiogram.enums import ChatType
from aiogram.filters import BaseFilter
from aiogram.types import CallbackQuery, InaccessibleMessage, Message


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
