"""OcrPipeline — orchestrates download -> preprocess -> Textract -> Gemini."""

from __future__ import annotations

import asyncio
import io
from typing import TYPE_CHECKING

import structlog
from PIL import Image

from libs.ocr.gemini_service import GeminiService
from libs.ocr.models import PassportOcrResult
from libs.ocr.textract_service import TextractService

if TYPE_CHECKING:
    from aiogram import Bot

logger = structlog.get_logger(__name__)

_MAX_SIDE = 2000


def _preprocess(image_bytes: bytes) -> bytes:
    """Resize image if larger than _MAX_SIDE pixels. Runs in thread."""
    img = Image.open(io.BytesIO(image_bytes))
    w, h = img.size
    if w <= _MAX_SIDE and h <= _MAX_SIDE:
        return image_bytes

    ratio = min(_MAX_SIDE / w, _MAX_SIDE / h)
    new_size = (int(w * ratio), int(h * ratio))
    img = img.resize(new_size, Image.Resampling.LANCZOS)  # type: ignore[assignment]
    logger.info("image_resized", original=(w, h), new=new_size)

    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=85)
    return buf.getvalue()


class OcrPipeline:
    """Download image from Telegram -> preprocess -> Textract -> Gemini."""

    __slots__ = ("_gemini", "_textract")

    def __init__(self, textract: TextractService, gemini: GeminiService) -> None:
        self._textract = textract
        self._gemini = gemini

    async def recognize(self, file_id: str, bot: Bot) -> PassportOcrResult:
        """Full OCR pipeline: download -> preprocess -> recognize -> extract."""
        buf = await bot.download(file_id)
        assert buf is not None
        image_bytes = buf.read()
        logger.info("image_downloaded", file_id=file_id, size=len(image_bytes))

        # Preprocess (resize in thread to avoid blocking)
        processed = await asyncio.to_thread(_preprocess, image_bytes)

        # Textract: image -> raw text
        raw_text = await self._textract.recognize(processed)

        # Gemini: raw text -> structured name
        result = await self._gemini.extract_name(raw_text)
        logger.info("ocr_pipeline_complete", full_name=result.full_name())
        return result
