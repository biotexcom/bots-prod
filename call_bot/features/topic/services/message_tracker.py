"""MessageTracker — protocols + FSM implementation for message ID tracking."""

import contextlib
from typing import Any, Protocol, runtime_checkable

import structlog
from aiogram import Bot
from aiogram.exceptions import TelegramAPIError
from aiogram.fsm.context import FSMContext

logger = structlog.get_logger(__name__)


@runtime_checkable
class BulkMessageTracker(Protocol):
    """Bulk message tracking — track IDs and delete all at once."""

    async def track(self, message_id: int) -> None: ...

    async def send_and_track(
        self,
        bot: Bot,
        chat_id: int,
        text: str,
        *,
        message_thread_id: int | None = None,
        **kwargs: Any,
    ) -> int: ...

    async def clear_all(self, bot: Bot, chat_id: int) -> int: ...


@runtime_checkable
class NamedMessageTracker(Protocol):
    """Named message tracking — store/retrieve/delete individual messages by name."""

    async def track_named(self, name: str, message_id: int) -> None: ...
    async def get_named(self, name: str) -> int | None: ...
    async def delete_named(self, name: str, bot: Bot, *, chat_id: int) -> None: ...


_BULK_KEY = "tracked_msg_ids"
_NAMED_PREFIX = "named_msg:"


class FSMMessageTracker:
    """FSM-backed implementation of both bulk and named message tracking."""

    __slots__ = ("_state",)

    def __init__(self, state: FSMContext) -> None:
        self._state = state

    # ── Bulk tracking ──────────────────────────────────────────────

    async def track(self, message_id: int) -> None:
        """Add a message ID to the bulk tracked list."""
        data = await self._state.get_data()
        ids: list[int] = data.get(_BULK_KEY, [])
        ids.append(message_id)
        await self._state.update_data({_BULK_KEY: ids})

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
        ids: list[int] = data.get(_BULK_KEY, [])
        if not ids:
            return 0
        try:
            await bot.delete_messages(chat_id, ids)
        except TelegramAPIError:
            logger.warning("failed_to_delete_messages", chat_id=chat_id, count=len(ids))
        await self._state.update_data({_BULK_KEY: []})
        return len(ids)

    # ── Named tracking ─────────────────────────────────────────────

    async def track_named(self, name: str, message_id: int) -> None:
        """Store a message ID under a name and add to bulk list."""
        data = await self._state.get_data()
        ids: list[int] = data.get(_BULK_KEY, [])
        ids.append(message_id)
        await self._state.update_data(
            {
                f"{_NAMED_PREFIX}{name}": message_id,
                _BULK_KEY: ids,
            }
        )

    async def get_named(self, name: str) -> int | None:
        """Get a named message ID, or None if not stored."""
        data = await self._state.get_data()
        return data.get(f"{_NAMED_PREFIX}{name}")

    async def delete_named(self, name: str, bot: Bot, *, chat_id: int) -> None:
        """Delete a named message and clear its key."""
        data = await self._state.get_data()
        msg_id = data.get(f"{_NAMED_PREFIX}{name}")
        if msg_id is None:
            return
        with contextlib.suppress(TelegramAPIError):
            await bot.delete_message(chat_id, msg_id)
        await self._state.update_data({f"{_NAMED_PREFIX}{name}": None})
