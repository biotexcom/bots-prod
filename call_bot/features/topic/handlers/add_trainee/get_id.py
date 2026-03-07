"""Step 1: Get Telegram ID for new trainee."""

import structlog
from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from call_bot.features.topic.callbacks import TopicMenuCallback
from call_bot.features.topic.services.message_tracker import FSMMessageTracker
from call_bot.features.topic.states import TopicSG
from call_bot.features.topic.templates import GetIdTemplates, GetPassportTemplates

logger = structlog.get_logger(__name__)

_MAX_ID_LENGTH = 15


def create_router() -> Router:
    """Create get-id sub-router."""
    router = Router(name="topic_get_id")

    @router.callback_query(TopicMenuCallback.filter(F.action == "add_manager"))
    async def on_add_manager(callback: CallbackQuery, state: FSMContext) -> None:
        """Ask owner to enter trainee's Telegram ID."""
        msg = callback.message
        assert isinstance(msg, Message)
        assert callback.bot is not None
        tracker = FSMMessageTracker(state)
        await tracker.send_and_track(
            callback.bot,
            msg.chat.id,
            GetIdTemplates.enter_manager_id(),
            message_thread_id=msg.message_thread_id,
        )
        await state.set_state(TopicSG.waiting_manager_id)
        await callback.answer()

    @router.message(TopicSG.waiting_manager_id)
    async def on_manager_id_entered(
        message: Message,
        state: FSMContext,
    ) -> None:
        """Validate Telegram ID format, proceed to passport photo."""
        assert message.bot is not None
        tracker = FSMMessageTracker(state)
        await tracker.track(message.message_id)

        text = (message.text or "").strip()
        if not text.isdigit() or len(text) > _MAX_ID_LENGTH:
            await tracker.send_and_track(
                message.bot,
                message.chat.id,
                GetIdTemplates.invalid_manager_id(),
                message_thread_id=message.message_thread_id,
            )
            return

        telegram_id = int(text)
        await state.update_data(telegram_id=telegram_id)
        logger.info("trainee_id_entered", telegram_id=telegram_id)

        await tracker.send_and_track(
            message.bot,
            message.chat.id,
            GetPassportTemplates.ask_passport_photo(),
            message_thread_id=message.message_thread_id,
        )
        await state.set_state(TopicSG.waiting_passport_photo)

    return router
