"""Send persistent menu message to a forum topic at startup."""

import structlog
from aiogram import Bot
from aiogram.types import InlineKeyboardMarkup

logger = structlog.get_logger(__name__)


async def provide_menu(
    bot: Bot,
    *,
    group_id: int | None,
    thread_id: int | None,
    header: str,
    keyboard: InlineKeyboardMarkup,
    log_prefix: str,
) -> int | None:
    """Send menu to forum topic. Returns sent message_id or None if not configured."""
    if group_id is None or thread_id is None:
        logger.info(
            "topic_menu_skipped",
            domain=log_prefix,
            reason="topic not configured",
        )
        return None
    sent = await bot.send_message(
        chat_id=group_id,
        text=header,
        reply_markup=keyboard,
        message_thread_id=thread_id,
    )
    logger.info(
        "topic_menu_sent",
        domain=log_prefix,
        group_id=group_id,
        thread_id=thread_id,
        message_id=sent.message_id,
    )
    return sent.message_id
