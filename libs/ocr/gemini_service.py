"""GeminiService — structured extraction via Gemini API."""

from __future__ import annotations

import asyncio

import stamina
import structlog
from google import genai
from google.genai import types
from pydantic import BaseModel

from libs.ocr.errors import OcrApiError

logger = structlog.get_logger(__name__)


class GeminiService:
    """Generic structured extraction: prompt + raw text → Pydantic model."""

    __slots__ = ("_client", "_model_name", "_semaphore")

    def __init__(self, api_key: str, model_name: str = "gemini-2.0-flash") -> None:
        self._client = genai.Client(api_key=api_key)
        self._model_name = model_name
        self._semaphore = asyncio.Semaphore(5)

    @stamina.retry(on=(ConnectionError, TimeoutError), attempts=3, timeout=15)
    async def extract[T: BaseModel](
        self, prompt: str, raw_text: str, schema: type[T]
    ) -> T:
        """Send prompt + raw text to Gemini, return validated Pydantic model."""
        contents = f"{prompt}\n\nOCR text:\n{raw_text}"
        config = types.GenerateContentConfig(
            response_mime_type="application/json",
            response_json_schema=schema,
        )
        async with self._semaphore:
            try:
                response = await self._client.aio.models.generate_content(
                    model=self._model_name,
                    contents=contents,
                    config=config,
                )
            except Exception as exc:
                if isinstance(exc, (ConnectionError, TimeoutError)):
                    raise
                logger.error("gemini_api_error", error=str(exc))
                raise OcrApiError(f"Gemini API error: {exc}") from exc

        logger.info("gemini_response", length=len(response.text))
        return schema.model_validate_json(response.text)
