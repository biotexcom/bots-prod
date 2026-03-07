"""Tests for OcrPipeline."""

import io
from unittest.mock import AsyncMock, patch

import pytest

from libs.ocr.errors import OcrApiError, OcrExtractionError
from libs.ocr.models import PassportOcrResult
from libs.ocr.ocr_pipeline import OcrPipeline

_FAKE_BYTES = b"fake_image_bytes"


def _make_bot(image_bytes: bytes = _FAKE_BYTES) -> AsyncMock:
    bot = AsyncMock()
    bot.download.return_value = io.BytesIO(image_bytes)
    return bot


def _make_pipeline(
    raw_text: str = "IVANOV IVAN",
    ocr_result: PassportOcrResult | None = None,
) -> OcrPipeline:
    textract = AsyncMock()
    textract.recognize.return_value = raw_text
    gemini = AsyncMock()
    gemini.extract_name.return_value = ocr_result or PassportOcrResult(
        "Ivanov", "Ivan", None
    )
    return OcrPipeline(textract, gemini)


@pytest.mark.asyncio(loop_scope="session")
class TestOcrPipeline:
    async def test_recognize_success(self) -> None:
        pipeline = _make_pipeline()
        bot = _make_bot()

        with patch("libs.ocr.ocr_pipeline._preprocess", return_value=_FAKE_BYTES):
            result = await pipeline.recognize("file123", bot)

        assert result.full_name() == "Ivanov Ivan"
        bot.download.assert_awaited_once_with("file123")

    async def test_recognize_passes_bytes_to_textract(self) -> None:
        pipeline = _make_pipeline()
        bot = _make_bot(b"real_bytes")

        with patch("libs.ocr.ocr_pipeline._preprocess", return_value=b"processed"):
            await pipeline.recognize("file123", bot)

        pipeline._textract.recognize.assert_awaited_once_with(b"processed")  # type: ignore[attr-defined]

    async def test_recognize_textract_error_propagates(self) -> None:
        pipeline = _make_pipeline()
        pipeline._textract.recognize.side_effect = OcrApiError("API down")  # type: ignore[attr-defined]
        bot = _make_bot()

        with (
            patch("libs.ocr.ocr_pipeline._preprocess", return_value=_FAKE_BYTES),
            pytest.raises(OcrApiError, match="API down"),
        ):
            await pipeline.recognize("file123", bot)

    async def test_recognize_gemini_error_propagates(self) -> None:
        pipeline = _make_pipeline()
        pipeline._gemini.extract_name.side_effect = OcrExtractionError("bad")  # type: ignore[attr-defined]
        bot = _make_bot()

        with (
            patch("libs.ocr.ocr_pipeline._preprocess", return_value=_FAKE_BYTES),
            pytest.raises(OcrExtractionError, match="bad"),
        ):
            await pipeline.recognize("file123", bot)
