"""provide_menu — sends the inline menu to the owner topic at bot startup."""

import structlog
from aiogram import Bot

from call_bot.config import get_settings
from call_bot.features.topic.menu import build_menu_keyboard
from call_bot.features.topic.templates import TopicTemplates

logger = structlog.get_logger(__name__)


async def provide_menu(bot: Bot) -> int | None:
    """Send the topic menu to the configured forum topic. Returns sent message_id."""
    settings = get_settings()
    if settings.owner_group_id is None or settings.owner_thread_id is None:
        logger.info("topic_menu_skipped", reason="owner_group not configured")
        return None
    keyboard = build_menu_keyboard()
    sent = await bot.send_message(
        chat_id=settings.owner_group_id,
        text=TopicTemplates.menu_header(),
        reply_markup=keyboard,
        message_thread_id=settings.owner_thread_id,
    )
    logger.info(
        "topic_menu_sent",
        group_id=settings.owner_group_id,
        thread_id=settings.owner_thread_id,
        message_id=sent.message_id,
    )
    return sent.message_id
