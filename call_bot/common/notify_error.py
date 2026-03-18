"""Shared error topic notification — single reusable function."""

import contextlib
import traceback

import structlog
from aiogram import Bot

from libs.config import Settings

logger = structlog.get_logger(__name__)

_MAX_TB_FRAMES = 5
_MAX_MSG_LEN = 4000


def format_error_message(exc: Exception, user_id: int | None) -> str:
    """Format exception with traceback for error topic notification."""
    tb_lines = traceback.format_exception(type(exc), exc, exc.__traceback__)
    tb_text = "".join(tb_lines[-_MAX_TB_FRAMES:])
    parts = [
        "⚠️ Unhandled error",
        "",
        f"User: {user_id}",
        f"{type(exc).__name__}: {exc}",
        "",
        "Traceback:",
        tb_text,
    ]
    text = "\n".join(parts)
    return text[:_MAX_MSG_LEN]


async def notify_error_topic(bot: Bot, settings: Settings, error_text: str) -> None:
    """Send error text to error topic. Best-effort, never raises."""
    if not settings.call.topic_group_id or not settings.call.error_topic_id:
        return
    with contextlib.suppress(Exception):
        await bot.send_message(
            chat_id=settings.call.topic_group_id,
            message_thread_id=settings.call.error_topic_id,
            text=error_text[:_MAX_MSG_LEN],
        )
