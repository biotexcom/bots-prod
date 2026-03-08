"""Poller monitor — read-only view of active pollers."""

import structlog
from aiogram import F, Router
from aiogram.types import CallbackQuery, Message

from call_bot.common.active_pollers import get_active_pollers
from call_bot.common.schedule_delete import schedule_delete
from call_bot.features.topic.callbacks import TopicMenuCallback
from call_bot.features.topic.templates import MonitorTemplates

logger = structlog.get_logger(__name__)

_AUTO_DELETE_DELAY = 30.0


def create_router() -> Router:
    """Create monitor sub-router."""
    router = Router(name="topic_monitor")

    @router.callback_query(TopicMenuCallback.filter(F.action == "pollers"))
    async def on_pollers(callback: CallbackQuery) -> None:
        """Show active pollers status."""
        pollers = get_active_pollers()
        if not pollers:
            await callback.answer(
                MonitorTemplates.no_active_pollers(), show_alert=True,
            )
            return

        text = MonitorTemplates.poller_list(pollers)
        msg = callback.message
        assert isinstance(msg, Message)
        assert callback.bot is not None
        reply = await msg.answer(text)
        schedule_delete(callback.bot, msg.chat.id, [reply.message_id], _AUTO_DELETE_DELAY)
        await callback.answer()
        logger.info("pollers_displayed", count=len(pollers))

    return router
