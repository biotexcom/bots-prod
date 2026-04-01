"""Shared clear handler — reusable sub-router for any topic feature."""

import structlog
from aiogram import F, Router
from aiogram.filters.callback_data import CallbackData
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from libs.common.message_tracker import FSMMessageTracker
from libs.templates.topic import TopicTemplates

logger = structlog.get_logger(__name__)


def create_clear_router(
    *,
    name: str,
    callback_cls: type[CallbackData],
    action_value: str,
    log_event: str,
) -> Router:
    """Create a clear sub-router that deletes tracked messages and resets FSM."""
    router = Router(name=name)

    @router.callback_query(callback_cls.filter(F.action == action_value))
    async def on_clear(callback: CallbackQuery, state: FSMContext) -> None:
        """Delete all tracked messages and clear FSM."""
        msg = callback.message
        assert isinstance(msg, Message)
        assert callback.bot is not None
        tracker = FSMMessageTracker(state)
        await tracker.clear_all(callback.bot, msg.chat.id)
        await state.clear()
        logger.info(log_event, chat_id=msg.chat.id)
        await callback.answer(TopicTemplates.cleared(), show_alert=False)

    return router
