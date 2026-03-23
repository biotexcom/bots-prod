"""CallPassportRecognizer — call_bot-specific passport OCR."""

from __future__ import annotations

from typing import TYPE_CHECKING

import structlog

from call_bot.models.ocr import CallPassportResult
from libs.ocr.errors import OcrExtractionError
from libs.ocr.gemini_service import GeminiService
from libs.ocr.ocr_pipeline import OcrPipeline

if TYPE_CHECKING:
    from aiogram import Bot

logger = structlog.get_logger(__name__)

_PROMPT = """\
Extract the person's name from this passport OCR text.
Return JSON with fields: last_name, first_name, middle_name, error.
If a field cannot be determined, set it to null.
If the text is unreadable or not a passport, set error to the reason in Russian.
"""


class CallPassportRecognizer:
    """Passport name extraction: OcrPipeline (raw text) + Gemini (structured)."""

    __slots__ = ("_gemini", "_pipeline")

    def __init__(self, pipeline: OcrPipeline, gemini: GeminiService) -> None:
        self._pipeline = pipeline
        self._gemini = gemini

    async def recognize(self, file_id: str, bot: Bot) -> CallPassportResult:
        """Full OCR: download → preprocess → Textract → Gemini → result."""
        raw_text = await self._pipeline.get_raw_text(file_id, bot)

        result = await self._gemini.extract(
            prompt=_PROMPT,
            raw_text=raw_text,
            schema=CallPassportResult,
        )
        logger.info(
            "passport_extracted",
            full_name=result.full_name(),
            has_error=result.error is not None,
        )

        if result.error:
            raise OcrExtractionError(result.error)
        if not result.full_name():
            raise OcrExtractionError("Имя не найдено в тексте")
        return result
