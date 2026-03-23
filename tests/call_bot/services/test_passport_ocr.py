"""Tests for CallPassportRecognizer."""

from unittest.mock import AsyncMock

import pytest

from call_bot.models.ocr import CallPassportResult
from call_bot.services.passport_ocr import CallPassportRecognizer
from libs.ocr.errors import OcrApiError, OcrExtractionError


def _make_recognizer(
    *,
    raw_text: str = "IVANOV IVAN",
    extract_result: CallPassportResult | None = None,
    extract_side_effect: Exception | None = None,
) -> CallPassportRecognizer:
    pipeline = AsyncMock()
    pipeline.get_raw_text.return_value = raw_text
    gemini = AsyncMock()
    if extract_side_effect:
        gemini.extract.side_effect = extract_side_effect
    else:
        gemini.extract.return_value = extract_result or CallPassportResult(
            last_name="Ivanov", first_name="Ivan"
        )
    return CallPassportRecognizer(pipeline=pipeline, gemini=gemini)


class TestCallPassportRecognizer:
    async def test_recognize_success(self) -> None:
        recognizer = _make_recognizer()
        bot = AsyncMock()
        result = await recognizer.recognize("file123", bot)
        assert result.full_name() == "Ivanov Ivan"
        assert result.error is None

    async def test_recognize_passes_file_id_to_pipeline(self) -> None:
        recognizer = _make_recognizer()
        bot = AsyncMock()
        await recognizer.recognize("file123", bot)
        recognizer._pipeline.get_raw_text.assert_awaited_once_with("file123", bot)  # type: ignore[attr-defined]

    async def test_recognize_passes_prompt_and_schema_to_gemini(self) -> None:
        recognizer = _make_recognizer()
        bot = AsyncMock()
        await recognizer.recognize("file123", bot)
        call_kwargs = recognizer._gemini.extract.call_args.kwargs  # type: ignore[attr-defined]
        assert call_kwargs.get("schema") == CallPassportResult

    async def test_recognize_error_field_raises_extraction_error(self) -> None:
        recognizer = _make_recognizer(
            extract_result=CallPassportResult(error="фото размытое")
        )
        bot = AsyncMock()
        with pytest.raises(OcrExtractionError, match="фото размытое"):
            await recognizer.recognize("file123", bot)

    async def test_recognize_empty_name_raises_extraction_error(self) -> None:
        recognizer = _make_recognizer(
            extract_result=CallPassportResult()
        )
        bot = AsyncMock()
        with pytest.raises(OcrExtractionError, match="Имя не найдено"):
            await recognizer.recognize("file123", bot)

    async def test_recognize_pipeline_error_propagates(self) -> None:
        pipeline = AsyncMock()
        pipeline.get_raw_text.side_effect = OcrApiError("Textract down")
        gemini = AsyncMock()
        recognizer = CallPassportRecognizer(pipeline=pipeline, gemini=gemini)
        bot = AsyncMock()
        with pytest.raises(OcrApiError, match="Textract down"):
            await recognizer.recognize("file123", bot)

    async def test_recognize_gemini_error_propagates(self) -> None:
        recognizer = _make_recognizer(extract_side_effect=OcrApiError("Gemini down"))
        bot = AsyncMock()
        with pytest.raises(OcrApiError, match="Gemini down"):
            await recognizer.recognize("file123", bot)
