"""Poller monitor — read-only view of active pollers."""

import structlog
from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from call_bot.common.active_pollers import get_active_pollers
from call_bot.features.topic.callbacks import TopicMenuCallback
from call_bot.features.topic.services.message_tracker import FSMMessageTracker
from call_bot.features.topic.templates import MonitorTemplates

logger = structlog.get_logger(__name__)


def create_router() -> Router:
    """Create monitor sub-router."""
    router = Router(name="topic_monitor")

    @router.callback_query(TopicMenuCallback.filter(F.action == "pollers"))
    async def on_pollers(callback: CallbackQuery, state: FSMContext) -> None:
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
        tracker = FSMMessageTracker(state)
        await tracker.send_and_track(
            callback.bot,  # type: ignore[arg-type]
            msg.chat.id,
            text,
            message_thread_id=msg.message_thread_id,
        )
        await callback.answer()
        logger.info("pollers_displayed", count=len(pollers))

    return router
