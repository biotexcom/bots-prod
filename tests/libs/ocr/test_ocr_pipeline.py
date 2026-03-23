"""Tests for OcrPipeline.get_raw_text()."""

import io
from unittest.mock import AsyncMock, patch

import pytest

from libs.ocr.errors import OcrApiError
from libs.ocr.ocr_pipeline import OcrPipeline

_FAKE_BYTES = b"fake_image_bytes"


def _make_bot(image_bytes: bytes = _FAKE_BYTES) -> AsyncMock:
    bot = AsyncMock()
    bot.download.return_value = io.BytesIO(image_bytes)
    return bot


def _make_pipeline(raw_text: str = "IVANOV IVAN") -> OcrPipeline:
    textract = AsyncMock()
    textract.recognize.return_value = raw_text
    return OcrPipeline(textract)


class TestOcrPipelineGetRawText:
    async def test_returns_raw_text(self) -> None:
        pipeline = _make_pipeline(raw_text="IVANOV IVAN")
        bot = _make_bot()
        with patch("libs.ocr.ocr_pipeline._preprocess", return_value=_FAKE_BYTES):
            result = await pipeline.get_raw_text("file123", bot)
        assert result == "IVANOV IVAN"

    async def test_downloads_file_from_bot(self) -> None:
        pipeline = _make_pipeline()
        bot = _make_bot()
        with patch("libs.ocr.ocr_pipeline._preprocess", return_value=_FAKE_BYTES):
            await pipeline.get_raw_text("file123", bot)
        bot.download.assert_awaited_once_with("file123")

    async def test_passes_preprocessed_bytes_to_textract(self) -> None:
        pipeline = _make_pipeline()
        bot = _make_bot(b"real_bytes")
        with patch("libs.ocr.ocr_pipeline._preprocess", return_value=b"processed"):
            await pipeline.get_raw_text("file123", bot)
        pipeline._textract.recognize.assert_awaited_once_with(b"processed")  # type: ignore[attr-defined]

    async def test_textract_error_propagates(self) -> None:
        pipeline = _make_pipeline()
        pipeline._textract.recognize.side_effect = OcrApiError("API down")  # type: ignore[attr-defined]
        bot = _make_bot()
        with (
            patch("libs.ocr.ocr_pipeline._preprocess", return_value=_FAKE_BYTES),
            pytest.raises(OcrApiError, match="API down"),
        ):
            await pipeline.get_raw_text("file123", bot)
