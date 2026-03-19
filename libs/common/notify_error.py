"""Shared error topic notification — single reusable function."""

import contextlib
import traceback

import structlog
from aiogram import Bot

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


async def notify_error_topic(
    bot: Bot,
    chat_id: int | None,
    thread_id: int | None,
    error_text: str,
) -> None:
    """Send error text to error topic. Best-effort, never raises."""
    if not chat_id or not thread_id:
        return
    with contextlib.suppress(Exception):
        await bot.send_message(
            chat_id=chat_id,
            message_thread_id=thread_id,
            text=error_text[:_MAX_MSG_LEN],
        )
