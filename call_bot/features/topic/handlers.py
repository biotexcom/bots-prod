"""Topic handlers — upload CSV, clear messages, add manager."""

import structlog
from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, ErrorEvent, Message
from dishka.integrations.aiogram import FromDishka, inject

from call_bot.errors import ImportValidationError
from call_bot.features.topic.callbacks import TopicMenuCallback
from call_bot.features.topic.services.message_tracker import MessageTracker
from call_bot.features.topic.templates import TopicTemplates
from call_bot.services.import_service import ImportService
from call_bot.services.protocols import ManagerReader

logger = structlog.get_logger(__name__)


class _TopicSG(StatesGroup):
    """Local FSM states for topic flows."""

    waiting_csv = State()
    waiting_manager_id = State()


def register_handlers(router: Router) -> None:
    """Register all topic handlers on the given router."""

    @router.callback_query(TopicMenuCallback.filter(F.action == "upload"))
    async def on_upload(callback: CallbackQuery, state: FSMContext) -> None:
        """Ask owner to send a CSV file."""
        msg = callback.message
        assert isinstance(msg, Message)
        assert callback.bot is not None
        tracker = MessageTracker(state)
        await tracker.send_and_track(
            callback.bot,
            msg.chat.id,
            TopicTemplates.request_csv_file(),
            message_thread_id=msg.message_thread_id,
        )
        await state.set_state(_TopicSG.waiting_csv)
        await callback.answer()

    @router.message(_TopicSG.waiting_csv, F.document)
    @inject
    async def on_csv_received(
        message: Message,
        state: FSMContext,
        import_service: FromDishka[ImportService],
    ) -> None:
        """Download CSV and import contacts."""
        assert message.document is not None
        assert message.bot is not None
        file_name = message.document.file_name or ""
        tracker = MessageTracker(state)

        if not file_name.lower().endswith(".csv"):
            await tracker.send_and_track(
                message.bot,
                message.chat.id,
                TopicTemplates.invalid_file(),
                message_thread_id=message.message_thread_id,
            )
            return

        # Track the user's file message
        await tracker.track(message.message_id)

        # Send processing message
        await tracker.send_and_track(
            message.bot,
            message.chat.id,
            TopicTemplates.processing(),
            message_thread_id=message.message_thread_id,
        )

        buf = await message.bot.download(message.document)
        assert buf is not None
        content = buf.read()

        result = await import_service.import_csv(content)
        await state.clear()

        logger.info(
            "topic_csv_import_completed",
            total=result.total,
            imported=result.imported,
            skipped=result.skipped,
        )

        await tracker.send_and_track(
            message.bot,
            message.chat.id,
            TopicTemplates.import_result(
                total=result.total,
                imported=result.imported,
                skipped=result.skipped,
            ),
            message_thread_id=message.message_thread_id,
        )

    @router.message(_TopicSG.waiting_csv)
    async def on_non_csv_in_upload(message: Message, state: FSMContext) -> None:
        """Remind owner to send a CSV file."""
        assert message.bot is not None
        tracker = MessageTracker(state)
        await tracker.track(message.message_id)
        await tracker.send_and_track(
            message.bot,
            message.chat.id,
            TopicTemplates.request_csv_file(),
            message_thread_id=message.message_thread_id,
        )

    @router.callback_query(TopicMenuCallback.filter(F.action == "clear"))
    async def on_clear(callback: CallbackQuery, state: FSMContext) -> None:
        """Delete all tracked messages and clear FSM."""
        msg = callback.message
        assert isinstance(msg, Message)
        assert callback.bot is not None
        tracker = MessageTracker(state)
        await tracker.clear_all(callback.bot, msg.chat.id)
        await state.clear()
        await callback.answer(TopicTemplates.cleared(), show_alert=True)

    @router.callback_query(TopicMenuCallback.filter(F.action == "add_manager"))
    async def on_add_manager(callback: CallbackQuery, state: FSMContext) -> None:
        """Ask owner to enter manager's Telegram ID."""
        msg = callback.message
        assert isinstance(msg, Message)
        assert callback.bot is not None
        tracker = MessageTracker(state)
        await tracker.send_and_track(
            callback.bot,
            msg.chat.id,
            TopicTemplates.enter_manager_id(),
            message_thread_id=msg.message_thread_id,
        )
        await state.set_state(_TopicSG.waiting_manager_id)
        await callback.answer()

    @router.message(_TopicSG.waiting_manager_id)
    @inject
    async def on_manager_id_entered(
        message: Message,
        state: FSMContext,
        manager_reader: FromDishka[ManagerReader],
    ) -> None:
        """Validate Telegram ID, check DB, return link or error."""
        assert message.bot is not None
        tracker = MessageTracker(state)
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
        await state.clear()

        await tracker.send_and_track(
            message.bot,
            message.chat.id,
            TopicTemplates.manager_link(bot_username=bot_username),
            message_thread_id=message.message_thread_id,
        )

    @router.errors()
    async def topic_error_handler(event: ErrorEvent) -> bool:
        """Handle topic-specific errors with user-friendly messages."""
        if isinstance(event.exception, ImportValidationError):
            logger.warning(
                "topic_import_validation_error",
                error=event.exception.message,
            )
            if event.update.message is not None:
                await event.update.message.answer(
                    TopicTemplates.import_error(event.exception.message),
                )
            return True
        return False
