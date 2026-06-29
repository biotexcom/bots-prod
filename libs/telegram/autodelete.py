"""Awaited self-deleting error reply (AD1 §1).

Unifies the «wrong-value» handler reply with the «wrong-type» middleware
block (middleware.md §11): the user's message AND the bot reply both vanish
after `delay`, while the persistent step prompt stays so the user retries on
a clean screen.
"""

from __future__ import annotations

import structlog
from aiogram.exceptions import TelegramForbiddenError
from aiogram.types import Message

from libs.telegram.schedule_delete import schedule_delete

logger = structlog.get_logger(__name__)


async def reply_and_autodelete(
    message: Message, text: str, *, delay: float = 3.0
) -> None:
    """Reply with `text`, then schedule deletion of BOTH the reply and the
    user's message after `delay` seconds.

    `async def` + awaited (AD1-1): the reply is a direct UX response, not
    background work. The auto-delete itself stays fire-and-forget
    (`schedule_delete`). Bot-blocked → suppress (no reply id to delete);
    other errors propagate.
    """
    assert message.bot is not None
    try:
        reply = await message.answer(text)
    except TelegramForbiddenError:
        logger.warning("autodelete_reply_blocked", chat_id=message.chat.id)
        return
    schedule_delete(
        message.bot,
        message.chat.id,
        [message.message_id, reply.message_id],
        delay,
    )
