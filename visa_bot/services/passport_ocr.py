"""VisaPassportRecognizer — visa-specific passport OCR."""

from __future__ import annotations

from typing import TYPE_CHECKING

import structlog

from libs.ocr.errors import OcrExtractionError
from libs.ocr.gemini_service import GeminiService
from libs.ocr.ocr_pipeline import OcrPipeline
from visa_bot.common.date_utils import parse_date
from visa_bot.models.ocr import PassportOcrResult

if TYPE_CHECKING:
    from aiogram import Bot

logger = structlog.get_logger(__name__)

_PROMPT = """\
Extract data from this foreign passport (загранпаспорт) OCR text.
Return JSON with fields: last_name, first_name, middle_name, date_of_birth, \
passport_number, valid_until, error.
- date_of_birth and valid_until: use DD.MM.YYYY format.
- If a field cannot be determined, set it to null.
- If the text is unreadable or not a passport, set error to the specific reason \
in Russian: which field is unreadable and why (glare, finger, cropped, blurry).
"""


class VisaPassportRecognizer:
    """Passport data extraction: OcrPipeline (raw text) + Gemini (structured)."""

    __slots__ = ("_gemini", "_pipeline")

    def __init__(self, pipeline: OcrPipeline, gemini: GeminiService) -> None:
        self._pipeline = pipeline
        self._gemini = gemini

    async def recognize(self, file_id: str, bot: Bot) -> PassportOcrResult:
        """Full OCR: download → preprocess → Textract → Gemini → validated result."""
        raw_text = await self._pipeline.get_raw_text(file_id, bot)

        result = await self._gemini.extract(
            prompt=_PROMPT,
            raw_text=raw_text,
            schema=PassportOcrResult,
        )
        logger.info(
            "visa_passport_extracted",
            has_error=result.error is not None,
            has_all_fields=result.has_required_fields(),
        )

        if result.error:
            raise OcrExtractionError(result.error)
        if not result.has_required_fields():
            raise OcrExtractionError(
                "Не удалось распознать все данные паспорта. "
                "Убедитесь, что фото чёткое и вся страница видна."
            )
        self._validate_dates(result)
        return result

    @staticmethod
    def _validate_dates(result: PassportOcrResult) -> None:
        """Validate date strings are parseable."""
        assert result.date_of_birth is not None
        assert result.valid_until is not None
        try:
            parse_date(result.date_of_birth)
        except ValueError:
            raise OcrExtractionError(
                f"Не удалось распознать дату рождения: {result.date_of_birth}"
            ) from None
        try:
            parse_date(result.valid_until)
        except ValueError:
            raise OcrExtractionError(
                f"Не удалось распознать срок действия паспорта: {result.valid_until}"
            ) from None
