"""MessageTracker — tracks bot message IDs via FSM data for batch deletion."""

from typing import Any

import structlog
from aiogram import Bot
from aiogram.fsm.context import FSMContext

logger = structlog.get_logger(__name__)


class MessageTracker:
    """Tracks bot message IDs in FSM data for later bulk deletion."""

    __slots__ = ("_state",)
    _KEY = "tracked_msg_ids"

    def __init__(self, state: FSMContext) -> None:
        self._state = state

    async def track(self, message_id: int) -> None:
        """Add a message ID to the tracked list."""
        data = await self._state.get_data()
        ids: list[int] = data.get(self._KEY, [])
        ids.append(message_id)
        await self._state.update_data(tracked_msg_ids=ids)

    async def send_and_track(
        self,
        bot: Bot,
        chat_id: int,
        text: str,
        *,
        message_thread_id: int | None = None,
        **kwargs: Any,
    ) -> int:
        """Send a message and track its ID. Returns message_id."""
        msg = await bot.send_message(
            chat_id, text, message_thread_id=message_thread_id, **kwargs
        )
        await self.track(msg.message_id)
        return msg.message_id

    async def clear_all(self, bot: Bot, chat_id: int) -> int:
        """Delete all tracked messages and clear the list. Returns count."""
        data = await self._state.get_data()
        ids: list[int] = data.get(self._KEY, [])
        if not ids:
            return 0
        try:
            await bot.delete_messages(chat_id, ids)
        except Exception:
            logger.warning("failed_to_delete_messages", chat_id=chat_id, count=len(ids))
        await self._state.update_data(tracked_msg_ids=[])
        return len(ids)
