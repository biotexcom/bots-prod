"""Callback entry + passport photo processing via OCR."""

from __future__ import annotations

import structlog
from aiogram import Bot, F, Router
from aiogram.exceptions import TelegramBadRequest, TelegramNotFound
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from dishka.integrations.aiogram import FromDishka, inject

from libs.common.message_tracker import FSMMessageTracker
from libs.ocr.errors import OcrApiError, OcrExtractionError
from visa_bot.common.date_utils import parse_date
from visa_bot.features.topic.callbacks import VisaMenuAction, VisaTopicMenuCallback
from visa_bot.features.topic.states import VisaTopicSG
from visa_bot.features.topic.templates import AddGirlTemplates
from visa_bot.services.protocols import GirlCreator, PassportPhotoRecognizer

logger = structlog.get_logger(__name__)


def create_router() -> Router:
    """Create photo sub-router for add-girl flow."""
    router = Router(name="visa_add_girl_photo")

    @router.callback_query(
        VisaTopicMenuCallback.filter(F.action == VisaMenuAction.ADD_GIRL),
    )
    async def on_add_girl(callback: CallbackQuery, state: FSMContext) -> None:
        """Menu button -> ask for passport photo."""
        msg = callback.message
        assert isinstance(msg, Message)
        assert callback.bot is not None
        await callback.answer()
        await state.set_state(VisaTopicSG.waiting_passport_photo)

        tracker = FSMMessageTracker(state)
        await tracker.send_and_track(
            callback.bot,
            msg.chat.id,
            AddGirlTemplates.ask_passport_photo(),
            message_thread_id=msg.message_thread_id,
        )

    @router.message(VisaTopicSG.waiting_passport_photo, F.photo)
    @inject
    async def on_photo_received(
        message: Message,
        state: FSMContext,
        ocr: FromDishka[PassportPhotoRecognizer],
        creator: FromDishka[GirlCreator],
    ) -> None:
        """Process compressed photo from Telegram."""
        assert message.photo is not None
        assert message.bot is not None
        file_id = message.photo[-1].file_id
        await _process_passport(message, state, ocr, creator, file_id)

    @router.message(VisaTopicSG.waiting_passport_photo, F.document)
    @inject
    async def on_document_received(
        message: Message,
        state: FSMContext,
        ocr: FromDishka[PassportPhotoRecognizer],
        creator: FromDishka[GirlCreator],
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
                AddGirlTemplates.invalid_document(),
                message_thread_id=message.message_thread_id,
            )
            return

        file_id = message.document.file_id
        await _process_passport(message, state, ocr, creator, file_id)

    return router


async def _process_passport(
    message: Message,
    state: FSMContext,
    ocr: PassportPhotoRecognizer,
    creator: GirlCreator,
    file_id: str,
) -> None:
    """Common passport processing: OCR -> create girl -> show result."""
    assert message.bot is not None
    bot = message.bot
    chat_id = message.chat.id
    thread_id = message.message_thread_id

    tracker = FSMMessageTracker(state)
    await tracker.track(message.message_id)

    processing_msg_id = await tracker.send_and_track(
        bot,
        chat_id,
        AddGirlTemplates.processing_photo(),
        message_thread_id=thread_id,
    )

    try:
        ocr_result = await ocr.recognize(file_id, bot)
    except OcrApiError:
        await _safe_edit(
            bot,
            chat_id,
            processing_msg_id,
            AddGirlTemplates.service_unavailable(),
            message_thread_id=thread_id,
        )
        raise
    except OcrExtractionError as exc:
        logger.warning("visa_ocr_extraction_failed", file_id=file_id)
        await _safe_edit(
            bot,
            chat_id,
            processing_msg_id,
            AddGirlTemplates.ocr_error(exc.message),
            message_thread_id=thread_id,
        )
        return

    # Parse dates (validated by recognizer — guaranteed not to fail)
    assert ocr_result.date_of_birth is not None
    assert ocr_result.valid_until is not None
    date_of_birth = parse_date(ocr_result.date_of_birth)
    valid_until = parse_date(ocr_result.valid_until)

    # Recognizer guarantees required fields are non-None
    assert ocr_result.first_name is not None
    assert ocr_result.last_name is not None
    assert ocr_result.passport_number is not None

    result = await creator.create_girl(
        first_name=ocr_result.first_name,
        last_name=ocr_result.last_name,
        patronymic=ocr_result.middle_name,
        date_of_birth=date_of_birth,
        passport_number=ocr_result.passport_number,
        valid_until=valid_until,
        file_id=file_id,
    )

    await _safe_edit(
        bot,
        chat_id,
        processing_msg_id,
        AddGirlTemplates.girl_added(
            full_name=ocr_result.full_name(),
            date_of_birth=date_of_birth,
            passport_number=result.passport.passport_number,
            valid_until=valid_until,
        ),
        message_thread_id=thread_id,
    )
    await state.set_state(None)
    logger.info("visa_girl_added", girl_id=str(result.girl.id))


async def _safe_edit(
    bot: Bot,
    chat_id: int,
    message_id: int,
    text: str,
    *,
    message_thread_id: int | None = None,
) -> None:
    """Edit message, fallback to send_message if edit fails."""
    try:
        await bot.edit_message_text(text, chat_id=chat_id, message_id=message_id)
    except TelegramBadRequest as e:
        if "message is not modified" in str(e):
            return
        logger.warning("edit_failed", chat_id=chat_id, error=str(e))
        await bot.send_message(chat_id, text, message_thread_id=message_thread_id)
    except TelegramNotFound:
        logger.warning("message_not_found", chat_id=chat_id)
        await bot.send_message(chat_id, text, message_thread_id=message_thread_id)
