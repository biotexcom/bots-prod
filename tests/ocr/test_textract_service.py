"""Tests for TextractService."""

from unittest.mock import MagicMock

import pytest
import pytest_asyncio

from libs.ocr.errors import OcrApiError
from libs.ocr.textract_service import TextractService


@pytest_asyncio.fixture
async def mock_client() -> MagicMock:
    return MagicMock()


@pytest_asyncio.fixture
async def service(mock_client: MagicMock) -> TextractService:
    return TextractService(mock_client)


@pytest.mark.asyncio(loop_scope="session")
class TestTextractService:
    async def test_recognize_extracts_lines(
        self, service: TextractService, mock_client: MagicMock
    ) -> None:
        mock_client.detect_document_text.return_value = {
            "Blocks": [
                {"BlockType": "LINE", "Text": "IVANOV"},
                {"BlockType": "LINE", "Text": "IVAN"},
                {"BlockType": "WORD", "Text": "ignored"},
            ]
        }
        result = await service.recognize(b"fake_image")
        assert result == "IVANOV\nIVAN"

    async def test_recognize_empty_blocks(
        self, service: TextractService, mock_client: MagicMock
    ) -> None:
        mock_client.detect_document_text.return_value = {"Blocks": []}
        result = await service.recognize(b"fake_image")
        assert result == ""

    async def test_recognize_client_error_raises_ocr_api_error(
        self, service: TextractService, mock_client: MagicMock
    ) -> None:
        from botocore.exceptions import ClientError

        mock_client.detect_document_text.side_effect = ClientError(
            {"Error": {"Code": "500", "Message": "fail"}}, "detect"
        )
        with pytest.raises(OcrApiError, match="Textract API error"):
            await service.recognize(b"fake_image")
