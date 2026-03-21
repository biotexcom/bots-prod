"""TextractService — AWS Textract document text detection."""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING, Any

import stamina
import structlog
from botocore.exceptions import ClientError

from libs.ocr.errors import OcrApiError

if TYPE_CHECKING:
    from mypy_boto3_textract import TextractClient

logger = structlog.get_logger(__name__)


class TextractService:
    """Extract raw text from image via AWS Textract."""

    __slots__ = ("_client",)

    def __init__(self, client: TextractClient) -> None:
        self._client = client

    @stamina.retry(on=(ClientError, TimeoutError), attempts=3, timeout=15)
    async def recognize(self, image_bytes: bytes) -> str:
        """Detect text in image. Returns raw text string."""
        try:
            response: dict[str, Any] = await asyncio.to_thread(
                self._client.detect_document_text,
                Document={"Bytes": image_bytes},
            )
        except ClientError as exc:
            logger.error("textract_api_error", error=str(exc))
            raise OcrApiError(f"Textract API error: {exc}") from exc

        blocks: list[dict[str, Any]] = response.get("Blocks", [])
        lines = [b["Text"] for b in blocks if b["BlockType"] == "LINE" and "Text" in b]
        raw_text = "\n".join(lines)
        logger.info("textract_recognized", line_count=len(lines))
        return raw_text
