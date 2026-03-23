"""Step 2: Get passport photo, run OCR pipeline."""

import structlog
from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import Message
from dishka.integrations.aiogram import FromDishka, inject

from call_bot.features.topic.states import TopicSG
from call_bot.features.topic.templates import (
    GetPassportTemplates,
    GetPseudonymTemplates,
)
from call_bot.services.protocols import PassportRecognizer
from libs.common.message_tracker import FSMMessageTracker
from libs.ocr.errors import OcrApiError, OcrExtractionError
from libs.ocr.templates import OcrTemplates

logger = structlog.get_logger(__name__)


def create_router() -> Router:
    """Create get-passport sub-router."""
    router = Router(name="topic_get_passport")

    @router.message(TopicSG.waiting_passport_photo, F.photo)
    @inject
    async def on_photo_received(
        message: Message,
        state: FSMContext,
        ocr: FromDishka[PassportRecognizer],
    ) -> None:
        """Process compressed photo from Telegram."""
        assert message.photo is not None
        assert message.bot is not None
        file_id = message.photo[-1].file_id
        await _process_passport(message, state, ocr, file_id)

    @router.message(TopicSG.waiting_passport_photo, F.document)
    @inject
    async def on_document_received(
        message: Message,
        state: FSMContext,
        ocr: FromDishka[PassportRecognizer],
    ) -> None:
        """Process uncompressed document (must be image/*)."""
        assert message.document is not None
        assert message.bot is not None
        tracker = FSMMessageTracker(state)
        await tracker.track(message.message_id)

        mime = message.document.mime_type or ""
        if not mime.startswith("image/"):
            await tracker.send_and_track(
                message.bot,
                message.chat.id,
                GetPassportTemplates.invalid_document_type(),
                message_thread_id=message.message_thread_id,
            )
            return

        file_id = message.document.file_id
        await _process_passport(message, state, ocr, file_id)

    return router


async def _process_passport(
    message: Message,
    state: FSMContext,
    ocr: PassportRecognizer,
    file_id: str,
) -> None:
    """Common passport processing: OCR -> show result -> next step."""
    assert message.bot is not None
    tracker = FSMMessageTracker(state)
    await tracker.track(message.message_id)

    await tracker.send_and_track(
        message.bot,
        message.chat.id,
        GetPassportTemplates.processing_photo(),
        message_thread_id=message.message_thread_id,
    )

    try:
        result = await ocr.recognize(file_id, message.bot)
    except OcrApiError:
        await tracker.send_and_track(
            message.bot,
            message.chat.id,
            OcrTemplates.service_unavailable(),
            message_thread_id=message.message_thread_id,
        )
        raise
    except OcrExtractionError as exc:
        logger.warning("ocr_extraction_failed", file_id=file_id)
        await tracker.send_and_track(
            message.bot,
            message.chat.id,
            OcrTemplates.unreadable_photo(reason=exc.message),
            message_thread_id=message.message_thread_id,
        )
        return

    full_name = result.full_name()
    await state.update_data(real_name=full_name)
    logger.info("passport_recognized", full_name=full_name)

    await tracker.send_and_track(
        message.bot,
        message.chat.id,
        GetPassportTemplates.passport_result(name=full_name),
        message_thread_id=message.message_thread_id,
    )
    await tracker.send_and_track(
        message.bot,
        message.chat.id,
        GetPseudonymTemplates.ask_pseudonym(),
        message_thread_id=message.message_thread_id,
    )
    await state.set_state(TopicSG.waiting_pseudonym)
