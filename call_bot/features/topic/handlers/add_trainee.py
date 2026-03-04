"""Add trainee flow — sub-router for topic feature."""

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from dishka.integrations.aiogram import FromDishka, inject

from call_bot.features.topic.callbacks import TopicMenuCallback
from call_bot.features.topic.services.message_tracker import FSMMessageTracker
from call_bot.features.topic.states import TopicSG
from call_bot.features.topic.templates import TopicTemplates
from call_bot.repositories.protocols import ManagerAuthChecker


def create_router() -> Router:
    """Create add-trainee sub-router with all handlers."""
    router = Router(name="topic_add_trainee")

    @router.callback_query(
        TopicMenuCallback.filter(F.action == "add_manager"),
    )
    async def on_add_manager(callback: CallbackQuery, state: FSMContext) -> None:
        """Ask owner to enter trainee's Telegram ID."""
        msg = callback.message
        assert isinstance(msg, Message)
        assert callback.bot is not None
        tracker = FSMMessageTracker(state)
        await tracker.send_and_track(
            callback.bot,
            msg.chat.id,
            TopicTemplates.enter_manager_id(),
            message_thread_id=msg.message_thread_id,
        )
        await state.set_state(TopicSG.waiting_manager_id)
        await callback.answer()

    @router.message(TopicSG.waiting_manager_id)
    @inject
    async def on_manager_id_entered(
        message: Message,
        state: FSMContext,
        manager_reader: FromDishka[ManagerAuthChecker],
    ) -> None:
        """Validate Telegram ID, check DB, return link or error."""
        assert message.bot is not None
        tracker = FSMMessageTracker(state)
        await tracker.track(message.message_id)

        text = (message.text or "").strip()
        if not text.isdigit():
            await tracker.send_and_track(
                message.bot,
                message.chat.id,
                TopicTemplates.invalid_manager_id(),
                message_thread_id=message.message_thread_id,
            )
            return

        telegram_id = int(text)
        manager = await manager_reader.get_by_telegram_id(telegram_id)

        if manager is None:
            await tracker.send_and_track(
                message.bot,
                message.chat.id,
                TopicTemplates.manager_not_found(),
                message_thread_id=message.message_thread_id,
            )
            return

        bot_me = await message.bot.get_me()
        bot_username = bot_me.username or ""
        await state.set_state(None)

        await tracker.send_and_track(
            message.bot,
            message.chat.id,
            TopicTemplates.manager_link(bot_username=bot_username),
            message_thread_id=message.message_thread_id,
        )

    return router
