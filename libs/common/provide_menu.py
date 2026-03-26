"""Topic menu lifecycle — send at startup, delete at shutdown."""

import structlog
from aiogram import Bot
from aiogram.exceptions import TelegramAPIError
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


async def delete_menu(
    bot: Bot,
    *,
    group_id: int | None,
    msg_id: int | None,
    log_prefix: str,
) -> None:
    """Delete menu message at shutdown. Safe — never raises."""
    if not msg_id or not group_id:
        return
    try:
        await bot.delete_message(group_id, msg_id)
        logger.info("topic_menu_deleted", domain=log_prefix, msg_id=msg_id)
    except TelegramAPIError:
        logger.debug("topic_menu_delete_failed", domain=log_prefix, msg_id=msg_id)
    except Exception:
        logger.exception("topic_menu_shutdown_error", domain=log_prefix)
