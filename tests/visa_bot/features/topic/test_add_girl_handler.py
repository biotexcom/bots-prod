"""Tests for add girl handler — callback entry + photo processing."""

from datetime import UTC, date, datetime
from uuid import uuid4

import pytest
from aiogram import Dispatcher

from libs.ocr.errors import OcrApiError, OcrExtractionError
from tests.mock_server import MockTelegramBot
from tests.visa_bot.features.topic.conftest import (
    OWNER_TG_ID,
    VisaMockHolder,
    visa_bot_kwargs,
)
from visa_bot.features.topic.callbacks import VisaMenuAction
from visa_bot.models.add_girl_result import AddGirlResult
from visa_bot.models.enums import Country, GirlStatus
from visa_bot.models.girl import Girl
from visa_bot.models.ocr import PassportOcrResult
from visa_bot.models.passport import Passport


def _ocr_result(**overrides: object) -> PassportOcrResult:
    defaults: dict[str, object] = {
        "last_name": "Мирзакаримова",
        "first_name": "Дильноза",
        "middle_name": "Азадбековна",
        "date_of_birth": "29.07.1990",
        "passport_number": "FA9011248",
        "valid_until": "16.01.2034",
    }
    return PassportOcrResult(**(defaults | overrides))


def _girl_result() -> AddGirlResult:
    girl_id = uuid4()
    return AddGirlResult(
        girl=Girl(
            id=girl_id,
            first_name="Дильноза",
            last_name="Мирзакаримова",
            patronymic="Азадбековна",
            date_of_birth=date(1990, 7, 29),
            status=GirlStatus.ACTIVE,
            current_country=Country.UZ,
            created_at=datetime(2026, 1, 1, tzinfo=UTC),
        ),
        passport=Passport(
            id=uuid4(),
            girl_id=girl_id,
            passport_number="FA9011248",
            full_name="Мирзакаримова Дильноза Азадбековна",
            valid_until=date(2034, 1, 16),
            is_current=True,
            created_at=datetime(2026, 1, 1, tzinfo=UTC),
        ),
    )


_ADD_GIRL_CB = f"visa_menu:{VisaMenuAction.ADD_GIRL}"


class TestAddGirlCallback:
    async def test_add_girl_button_asks_for_photo(
        self,
        visa_dp: Dispatcher,
        visa_holder: VisaMockHolder,
    ) -> None:
        async with MockTelegramBot(
            visa_dp,
            user_id=OWNER_TG_ID,
            **visa_bot_kwargs(),
        ) as bot:
            await bot.click_button(callback_data=_ADD_GIRL_CB, message_id=1)
            last = bot.get_last_bot_message()
            assert last is not None
            assert "📸" in last.text


class TestAddGirlPhoto:
    async def test_photo_success_creates_girl(
        self,
        visa_dp: Dispatcher,
        visa_holder: VisaMockHolder,
    ) -> None:
        visa_holder.ocr.recognize.return_value = _ocr_result()
        visa_holder.girl_creator.create_girl.return_value = _girl_result()

        async with MockTelegramBot(
            visa_dp,
            user_id=OWNER_TG_ID,
            **visa_bot_kwargs(),
        ) as bot:
            await bot.click_button(callback_data=_ADD_GIRL_CB, message_id=1)
            await bot.send_photo()

            last = bot.get_last_bot_message()
            assert last is not None
            assert "✅" in last.text
            assert "Мирзакаримова" in last.text
            visa_holder.girl_creator.create_girl.assert_awaited_once()

    async def test_ocr_extraction_error_shows_reason(
        self,
        visa_dp: Dispatcher,
        visa_holder: VisaMockHolder,
    ) -> None:
        visa_holder.ocr.recognize.side_effect = OcrExtractionError(
            "Фото размыто, текст нечитаемый",
        )

        async with MockTelegramBot(
            visa_dp,
            user_id=OWNER_TG_ID,
            **visa_bot_kwargs(),
        ) as bot:
            await bot.click_button(callback_data=_ADD_GIRL_CB, message_id=1)
            await bot.send_photo()

            last = bot.get_last_bot_message()
            assert last is not None
            assert "❌" in last.text
            assert "Фото размыто" in last.text
            visa_holder.girl_creator.create_girl.assert_not_awaited()

    async def test_ocr_api_error_shows_unavailable(
        self,
        visa_dp: Dispatcher,
        visa_holder: VisaMockHolder,
    ) -> None:
        visa_holder.ocr.recognize.side_effect = OcrApiError("Textract down")

        async with MockTelegramBot(
            visa_dp,
            user_id=OWNER_TG_ID,
            **visa_bot_kwargs(),
        ) as bot:
            await bot.click_button(callback_data=_ADD_GIRL_CB, message_id=1)
            with pytest.raises(OcrApiError):
                await bot.send_photo()

            last = bot.get_last_bot_message()
            assert last is not None
            assert "⚠️" in last.text

    async def test_document_image_success(
        self,
        visa_dp: Dispatcher,
        visa_holder: VisaMockHolder,
    ) -> None:
        visa_holder.ocr.recognize.return_value = _ocr_result()
        visa_holder.girl_creator.create_girl.return_value = _girl_result()

        async with MockTelegramBot(
            visa_dp,
            user_id=OWNER_TG_ID,
            **visa_bot_kwargs(),
        ) as bot:
            await bot.click_button(callback_data=_ADD_GIRL_CB, message_id=1)
            await bot.send_document(mime_type="image/jpeg", file_name="passport.jpg")

            last = bot.get_last_bot_message()
            assert last is not None
            assert "✅" in last.text
            visa_holder.girl_creator.create_girl.assert_awaited_once()

    async def test_document_non_image_rejected(
        self,
        visa_dp: Dispatcher,
        visa_holder: VisaMockHolder,
    ) -> None:
        async with MockTelegramBot(
            visa_dp,
            user_id=OWNER_TG_ID,
            **visa_bot_kwargs(),
        ) as bot:
            await bot.click_button(callback_data=_ADD_GIRL_CB, message_id=1)
            await bot.send_document(mime_type="application/pdf")

            last = bot.get_last_bot_message()
            assert last is not None
            assert "фото" in last.text.lower() or "изображение" in last.text.lower()
            visa_holder.ocr.recognize.assert_not_awaited()

    async def test_stays_in_state_after_ocr_error(
        self,
        visa_dp: Dispatcher,
        visa_holder: VisaMockHolder,
    ) -> None:
        """After OCR error, user can send another photo."""
        visa_holder.ocr.recognize.side_effect = [
            OcrExtractionError("Размыто"),
            _ocr_result(),
        ]
        visa_holder.girl_creator.create_girl.return_value = _girl_result()

        async with MockTelegramBot(
            visa_dp,
            user_id=OWNER_TG_ID,
            **visa_bot_kwargs(),
        ) as bot:
            await bot.click_button(callback_data=_ADD_GIRL_CB, message_id=1)
            await bot.send_photo()  # first attempt — error
            await bot.send_photo()  # second attempt — success

            last = bot.get_last_bot_message()
            assert last is not None
            assert "✅" in last.text
