"""Clear messages flow — sub-router for topic feature."""

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from call_bot.features.topic.callbacks import TopicMenuCallback
from call_bot.features.topic.services.message_tracker import FSMMessageTracker
from call_bot.features.topic.templates import TopicTemplates


def create_router() -> Router:
    """Create clear sub-router with all handlers."""
    router = Router(name="topic_clear")

    @router.callback_query(TopicMenuCallback.filter(F.action == "clear"))
    async def on_clear(callback: CallbackQuery, state: FSMContext) -> None:
        """Delete all tracked messages and clear FSM."""
        msg = callback.message
        assert isinstance(msg, Message)
        assert callback.bot is not None
        tracker = FSMMessageTracker(state)
        await tracker.clear_all(callback.bot, msg.chat.id)
        await state.clear()
        await callback.answer(TopicTemplates.cleared(), show_alert=True)

    return router
