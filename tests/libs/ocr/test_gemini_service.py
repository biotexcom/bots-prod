"""Tests for GeminiService with google-genai SDK."""

from unittest.mock import AsyncMock, MagicMock

import pytest
from google.genai import errors as genai_errors
from pydantic import BaseModel, ConfigDict

from libs.ocr.errors import OcrApiError
from libs.ocr.gemini_service import GeminiService


class FakeResult(BaseModel):
    model_config = ConfigDict(frozen=True)
    name: str | None = None
    error: str | None = None


def _make_service(
    *,
    response_text: str | None = None,
    side_effect: Exception | None = None,
) -> GeminiService:
    """Create GeminiService with mocked google-genai client."""
    service = GeminiService(api_key="fake", model_name="gemini-2.0-flash")
    mock_client = MagicMock()
    mock_response = MagicMock()
    mock_response.text = response_text or ""
    if side_effect:
        mock_client.aio.models.generate_content = AsyncMock(side_effect=side_effect)
    else:
        mock_client.aio.models.generate_content = AsyncMock(return_value=mock_response)
    object.__setattr__(service, "_client", mock_client)
    return service


class TestGeminiExtract:
    async def test_extract_valid_json(self) -> None:
        service = _make_service(response_text='{"name": "Ivan", "error": null}')
        result = await service.extract(
            prompt="Extract name",
            raw_text="IVAN",
            schema=FakeResult,
        )
        assert isinstance(result, FakeResult)
        assert result.name == "Ivan"
        assert result.error is None

    async def test_extract_with_error_field(self) -> None:
        service = _make_service(
            response_text='{"name": null, "error": "unreadable"}',
        )
        result = await service.extract(
            prompt="Extract name",
            raw_text="???",
            schema=FakeResult,
        )
        assert result.error == "unreadable"
        assert result.name is None

    async def test_extract_api_error_raises_ocr_api_error(self) -> None:
        api_err = genai_errors.APIError(code=500, response_json={"message": "API down"})
        service = _make_service(side_effect=api_err)
        with pytest.raises(OcrApiError, match="Gemini API error"):
            await service.extract(prompt="p", raw_text="t", schema=FakeResult)

    async def test_extract_connection_error_propagates(self) -> None:
        service = _make_service(side_effect=ConnectionError("timeout"))
        with pytest.raises(ConnectionError):
            await service.extract(prompt="p", raw_text="t", schema=FakeResult)

    async def test_extract_passes_schema_to_config(self) -> None:
        service = _make_service(response_text='{"name": "X", "error": null}')
        await service.extract(prompt="p", raw_text="t", schema=FakeResult)
        mock_client = service._client  # type: ignore[attr-defined]
        call_kwargs = mock_client.aio.models.generate_content.call_args
        config = call_kwargs.kwargs["config"]
        assert config.response_mime_type == "application/json"
        assert config.response_schema == FakeResult

    async def test_extract_builds_contents_from_prompt_and_text(self) -> None:
        service = _make_service(response_text='{"name": "X", "error": null}')
        await service.extract(
            prompt="My prompt",
            raw_text="OCR output",
            schema=FakeResult,
        )
        mock_client = service._client  # type: ignore[attr-defined]
        call_kwargs = mock_client.aio.models.generate_content.call_args
        contents = call_kwargs.kwargs["contents"]
        assert "My prompt" in contents
        assert "OCR output" in contents
