"""Tests for VisaPassportRecognizer service."""

from unittest.mock import AsyncMock

import pytest

from libs.ocr.errors import OcrExtractionError
from visa_bot.models.ocr import PassportOcrResult
from visa_bot.services.passport_ocr import VisaPassportRecognizer


@pytest.fixture
def pipeline() -> AsyncMock:
    mock = AsyncMock()
    mock.get_raw_text.return_value = "PASSPORT TEXT"
    return mock


@pytest.fixture
def gemini() -> AsyncMock:
    return AsyncMock()


@pytest.fixture
def recognizer(pipeline: AsyncMock, gemini: AsyncMock) -> VisaPassportRecognizer:
    return VisaPassportRecognizer(pipeline=pipeline, gemini=gemini)


class TestVisaPassportRecognizer:
    async def test_success_all_fields(
        self, recognizer: VisaPassportRecognizer, gemini: AsyncMock
    ) -> None:
        gemini.extract.return_value = PassportOcrResult(
            last_name="Мирзакаримова",
            first_name="Дильноза",
            middle_name="Азадбековна",
            date_of_birth="29.07.1990",
            passport_number="FA9011248",
            valid_until="16.01.2034",
        )
        bot = AsyncMock()
        result = await recognizer.recognize("file123", bot)
        assert result.last_name == "Мирзакаримова"
        assert result.passport_number == "FA9011248"

    async def test_gemini_error_field_raises(
        self, recognizer: VisaPassportRecognizer, gemini: AsyncMock
    ) -> None:
        gemini.extract.return_value = PassportOcrResult(
            error="Фото размыто, текст нечитаемый"
        )
        bot = AsyncMock()
        with pytest.raises(OcrExtractionError, match="Фото размыто"):
            await recognizer.recognize("file123", bot)

    async def test_missing_required_fields_raises(
        self, recognizer: VisaPassportRecognizer, gemini: AsyncMock
    ) -> None:
        gemini.extract.return_value = PassportOcrResult(
            last_name="Kim", first_name="Anna"
        )
        bot = AsyncMock()
        with pytest.raises(OcrExtractionError, match="Не удалось распознать"):
            await recognizer.recognize("file123", bot)

    async def test_invalid_date_of_birth_raises(
        self, recognizer: VisaPassportRecognizer, gemini: AsyncMock
    ) -> None:
        gemini.extract.return_value = PassportOcrResult(
            last_name="Kim",
            first_name="Anna",
            date_of_birth="not-a-date",
            passport_number="FA123",
            valid_until="01.01.2030",
        )
        bot = AsyncMock()
        with pytest.raises(OcrExtractionError, match="дату рождения"):
            await recognizer.recognize("file123", bot)

    async def test_invalid_valid_until_raises(
        self, recognizer: VisaPassportRecognizer, gemini: AsyncMock
    ) -> None:
        gemini.extract.return_value = PassportOcrResult(
            last_name="Kim",
            first_name="Anna",
            date_of_birth="01.01.1990",
            passport_number="FA123",
            valid_until="invalid",
        )
        bot = AsyncMock()
        with pytest.raises(OcrExtractionError, match="срок действия"):
            await recognizer.recognize("file123", bot)

    async def test_protocol_compliance(self) -> None:
        from visa_bot.services.protocols import PassportPhotoRecognizer

        assert isinstance(
            VisaPassportRecognizer(AsyncMock(), AsyncMock()),
            PassportPhotoRecognizer,
        )
