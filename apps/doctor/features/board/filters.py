"""DoctorGroupFilter — the doctor router only consumes updates from a bound group.

Built in `setup()` with the resolved group ids. An empty registry → empty set →
matches nothing, so an unbound bot never routes anything into the doctor feature.
"""

from __future__ import annotations

from aiogram.filters import BaseFilter
from aiogram.types import CallbackQuery, Message, TelegramObject


class DoctorGroupFilter(BaseFilter):
    """True only for updates from a configured doctor group."""

    __slots__ = ("_group_ids",)

    def __init__(self, group_ids: frozenset[int]) -> None:
        self._group_ids = group_ids

    async def __call__(self, event: TelegramObject) -> bool:
        if isinstance(event, Message):
            return event.chat.id in self._group_ids
        if isinstance(event, CallbackQuery):
            return (
                event.message is not None and event.message.chat.id in self._group_ids
            )
        return False
