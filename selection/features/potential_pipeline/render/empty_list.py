"""Render empty-list placeholder inside the '⭐ Потенциальные' topic."""

from __future__ import annotations

import structlog
from aiogram import Bot

from selection.features.potential_pipeline.templates import EmptyListTemplates
from selection.repositories.redis_potential_session import RedisPotentialSession

logger = structlog.get_logger(__name__)


async def render_empty_list(
    bot: Bot,
    *,
    telegram_id: int,
    thread_id: int,
    session: RedisPotentialSession,
) -> None:
    """Send the placeholder, then cache the msg_id for future updates."""
    msg = await bot.send_message(
        chat_id=telegram_id,
        message_thread_id=thread_id,
        text=EmptyListTemplates.no_candidates_yet(),
    )
    await session.save_msg_id(telegram_id, msg.message_id)
    logger.info(
        "empty_list_rendered",
        telegram_id=telegram_id,
        thread_id=thread_id,
        msg_id=msg.message_id,
    )
