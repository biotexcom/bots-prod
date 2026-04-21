"""Generic thread-id filter — one router per topic."""

from __future__ import annotations

from collections.abc import Awaitable, Callable

from aiogram.filters import BaseFilter
from aiogram.types import CallbackQuery, Message

type ThreadIdReader = Callable[[int], Awaitable[int | None]]


class TopicFilter(BaseFilter):
    """Pass events only when `message_thread_id == await reader(user_id)`.

    When the reader yields `None` (trainee hasn't created a topic yet) the filter
    passes everything — `/start` must still reach the handler to bootstrap the topic.
    """

    __slots__ = ("_reader",)

    def __init__(self, reader: ThreadIdReader) -> None:
        self._reader = reader

    async def __call__(self, event: Message | CallbackQuery) -> bool:
        user = event.from_user
        if user is None:
            return False
        expected = await self._reader(user.id)
        if expected is None:
            return True  # pre-migration compatibility / topic not yet created
        actual = _extract_thread_id(event)
        return actual == expected


def _extract_thread_id(event: Message | CallbackQuery) -> int | None:
    if isinstance(event, CallbackQuery):
        msg = event.message
        if msg is None or not isinstance(msg, Message):
            # None or InaccessibleMessage — no thread info available.
            return None
        return msg.message_thread_id
    return event.message_thread_id
