"""provide_menu — sends the inline menu to the owner topic at bot startup."""

import structlog
from aiogram import Bot

from call_bot.config import get_settings
from call_bot.features.topic.menu import build_menu_keyboard
from call_bot.features.topic.templates import TopicTemplates

logger = structlog.get_logger(__name__)


async def provide_menu(bot: Bot) -> None:
    """Send the topic menu to the configured forum topic."""
    settings = get_settings()
    keyboard = build_menu_keyboard()
    await bot.send_message(
        chat_id=settings.owner_group_id,
        text=TopicTemplates.menu_header(),
        reply_markup=keyboard,
        message_thread_id=settings.owner_thread_id,
    )
    logger.info(
        "topic_menu_sent",
        group_id=settings.owner_group_id,
        thread_id=settings.owner_thread_id,
    )
