"""ContentFilterMiddleware — blocks ALL messages on dialog sub-router.

Placed on dialog sub-router (message only, NOT callback_query).
/start is caught earlier by handlers/start.py — never reaches dialog.
Any message reaching dialog = junk -> reply + schedule_delete both after 3s.
"""

from collections.abc import Awaitable, Callable
from typing import Any

from aiogram import BaseMiddleware
from aiogram.types import Message, TelegramObject

from call_bot.common.schedule_delete import schedule_delete
from call_bot.features.trainee.templates import ManagerTemplates


class ContentFilterMiddleware(BaseMiddleware):
    """Block all messages reaching dialog, auto-delete both after 3s."""

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        if not isinstance(event, Message):
            return await handler(event, data)

        reply = await event.answer(ManagerTemplates.text_only())
        assert event.bot is not None
        schedule_delete(
            event.bot,
            event.chat.id,
            [event.message_id, reply.message_id],
        )
        return None
