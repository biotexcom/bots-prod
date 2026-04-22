"""Shared schedule_delete — auto-delete messages after a delay.

Used by ContentFilterMiddleware and other access-filter replies.
Fire-and-forget safe: tasks tracked in _pending set.
"""

import asyncio
from collections.abc import Sequence

import structlog
from aiogram import Bot
from aiogram.exceptions import TelegramAPIError

logger = structlog.get_logger(__name__)

_pending: set[asyncio.Task[None]] = set()


async def _delete_after(
    bot: Bot,
    chat_id: int,
    message_ids: Sequence[int],
    delay: float,
) -> None:
    """Wait then delete messages."""
    await asyncio.sleep(delay)
    try:
        await bot.delete_messages(chat_id, list(message_ids))
    except TelegramAPIError:
        logger.debug("auto_delete_failed", chat_id=chat_id, count=len(message_ids))


def schedule_delete(
    bot: Bot,
    chat_id: int,
    message_ids: Sequence[int],
    delay: float = 3.0,
) -> None:
    """Schedule message deletion after delay. Fire-and-forget safe."""
    if not message_ids:
        return
    task = asyncio.create_task(
        _delete_after(bot, chat_id, message_ids, delay),
        name=f"delete-{chat_id}",
    )
    _pending.add(task)
    task.add_done_callback(_pending.discard)
