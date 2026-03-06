"""Upload CSV flow — sub-router for topic feature."""

import structlog
from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from dishka.integrations.aiogram import FromDishka, inject

from call_bot.errors import ImportValidationError
from call_bot.features.topic.callbacks import TopicMenuCallback
from call_bot.features.topic.services.message_tracker import FSMMessageTracker
from call_bot.features.topic.states import TopicSG
from call_bot.features.topic.templates import TopicTemplates
from call_bot.services.protocols import CsvImporter

logger = structlog.get_logger(__name__)


def create_router() -> Router:
    """Create upload sub-router with all handlers."""
    router = Router(name="topic_upload_csv")

    @router.callback_query(TopicMenuCallback.filter(F.action == "upload"))
    async def on_upload(callback: CallbackQuery, state: FSMContext) -> None:
        """Ask owner to send a CSV file."""
        msg = callback.message
        assert isinstance(msg, Message)
        assert callback.bot is not None
        tracker = FSMMessageTracker(state)
        await tracker.send_and_track(
            callback.bot,
            msg.chat.id,
            TopicTemplates.request_csv_file(),
            message_thread_id=msg.message_thread_id,
        )
        await state.set_state(TopicSG.waiting_csv)
        await callback.answer()

    @router.message(TopicSG.waiting_csv, F.document)
    @inject
    async def on_csv_received(
        message: Message,
        state: FSMContext,
        import_service: FromDishka[CsvImporter],
    ) -> None:
        """Download CSV and import contacts."""
        assert message.document is not None
        assert message.bot is not None
        file_name = message.document.file_name or ""
        tracker = FSMMessageTracker(state)

        if not file_name.lower().endswith(".csv"):
            await tracker.track(message.message_id)
            await tracker.send_and_track(
                message.bot,
                message.chat.id,
                TopicTemplates.invalid_file(),
                message_thread_id=message.message_thread_id,
            )
            return

        await tracker.track(message.message_id)

        await tracker.send_and_track(
            message.bot,
            message.chat.id,
            TopicTemplates.processing(),
            message_thread_id=message.message_thread_id,
        )

        buf = await message.bot.download(message.document)
        assert buf is not None
        content = buf.read()

        try:
            result = await import_service.import_csv(content)
        except ImportValidationError as exc:
            await tracker.send_and_track(
                message.bot,
                message.chat.id,
                TopicTemplates.import_error(exc.message),
                message_thread_id=message.message_thread_id,
            )
            await state.set_state(None)
            return

        await state.set_state(None)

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

    @router.message(TopicSG.waiting_csv)
    async def on_non_csv_in_upload(message: Message, state: FSMContext) -> None:
        """Remind owner to send a CSV file."""
        assert message.bot is not None
        tracker = FSMMessageTracker(state)
        await tracker.track(message.message_id)
        await tracker.send_and_track(
            message.bot,
            message.chat.id,
            TopicTemplates.request_csv_file(),
            message_thread_id=message.message_thread_id,
        )

    return router
