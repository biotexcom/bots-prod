"""Tests for GeminiService."""

from unittest.mock import MagicMock

import pytest

from libs.ocr.errors import OcrApiError, OcrExtractionError
from libs.ocr.gemini_service import GeminiService
from libs.ocr.models import PassportOcrResult


def _mock_response(text: str) -> MagicMock:
    resp = MagicMock()
    resp.text = text
    return resp


def _service_with_mock(
    response: MagicMock | None = None,
    *,
    side_effect: Exception | None = None,
) -> tuple[GeminiService, MagicMock]:
    """Create service with a pre-configured mock model."""
    service = GeminiService(api_key="fake")
    mock_model = MagicMock()
    if side_effect:
        mock_model.generate_content.side_effect = side_effect
    else:
        mock_model.generate_content.return_value = response
    # Set client directly via object.__setattr__ (bypass __slots__)
    object.__setattr__(service, "_client", mock_model)
    return service, mock_model


@pytest.mark.asyncio(loop_scope="session")
class TestGeminiService:
    async def test_extract_name_valid_json(self) -> None:
        response = _mock_response(
            '{"last_name": "Ivanov", "first_name": "Ivan", "middle_name": "Ivanovich"}'
        )
        service, _ = _service_with_mock(response)
        result = await service.extract_name("IVANOV IVAN")
        assert result == PassportOcrResult("Ivanov", "Ivan", "Ivanovich")

    async def test_extract_name_strips_code_fence(self) -> None:
        response = _mock_response(
            '```json\n{"last_name": "Karimov",'
            ' "first_name": "Ali", "middle_name": null}\n```'
        )
        service, _ = _service_with_mock(response)
        result = await service.extract_name("KARIMOV ALI")
        assert result == PassportOcrResult("Karimov", "Ali", None)

    async def test_extract_name_invalid_json_raises_extraction_error(
        self,
    ) -> None:
        response = _mock_response("I cannot parse this text")
        service, _ = _service_with_mock(response)
        with pytest.raises(OcrExtractionError, match="invalid JSON"):
            await service.extract_name("garbage")

    async def test_extract_name_all_null_raises_extraction_error(self) -> None:
        response = _mock_response(
            '{"last_name": null, "first_name": null, "middle_name": null}'
        )
        service, _ = _service_with_mock(response)
        with pytest.raises(OcrExtractionError, match="No name fields"):
            await service.extract_name("unreadable")

    async def test_extract_name_api_error_raises_ocr_api_error(self) -> None:
        service, _ = _service_with_mock(side_effect=RuntimeError("API down"))
        with pytest.raises(OcrApiError, match="Gemini API error"):
            await service.extract_name("text")
