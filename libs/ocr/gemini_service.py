"""GeminiService — validate/structure raw OCR text via Gemini."""

from __future__ import annotations

import asyncio
import json
from typing import Any

import stamina
import structlog

from libs.ocr.errors import OcrApiError, OcrExtractionError
from libs.ocr.models import PassportOcrResult

logger = structlog.get_logger(__name__)

_PROMPT = """Extract the person's name from this passport OCR text.
Return ONLY a JSON object with these fields:
{{"last_name": "...", "first_name": "...", "middle_name": "..."}}

If a field cannot be determined, set it to null.
If you cannot find any name at all, return:
{{"last_name": null, "first_name": null, "middle_name": null}}.

OCR text:
{text}"""


class GeminiService:
    """Extract structured name from raw OCR text via Gemini."""

    __slots__ = ("_api_key", "_client", "_model_name", "_semaphore")

    def __init__(self, api_key: str, model_name: str = "gemini-2.0-flash") -> None:
        self._api_key = api_key
        self._model_name = model_name
        self._client: Any = None
        self._semaphore = asyncio.Semaphore(5)

    def _get_client(self) -> Any:
        """Lazy client initialization."""
        if self._client is None:
            import google.generativeai as genai

            genai.configure(api_key=self._api_key)  # type: ignore[attr-defined]
            self._client = genai.GenerativeModel(self._model_name)  # type: ignore[attr-defined]
        return self._client

    @stamina.retry(on=(ConnectionError, TimeoutError), attempts=3, timeout=15)
    async def extract_name(self, raw_text: str) -> PassportOcrResult:
        """Send raw OCR text to Gemini, parse JSON response."""
        async with self._semaphore:
            try:
                model = self._get_client()
                response = await asyncio.to_thread(
                    model.generate_content,
                    _PROMPT.format(text=raw_text),
                )
            except Exception as exc:
                if isinstance(exc, (ConnectionError, TimeoutError)):
                    raise
                logger.error("gemini_api_error", error=str(exc))
                raise OcrApiError(f"Gemini API error: {exc}") from exc

            text = response.text.strip()
            logger.info("gemini_response", raw_response=text[:200])

            # Strip markdown code fence if present
            if text.startswith("```"):
                text = text.split("\n", 1)[1] if "\n" in text else text[3:]
                text = text.rsplit("```", 1)[0].strip()

            try:
                data = json.loads(text)
            except json.JSONDecodeError as exc:
                logger.warning("gemini_invalid_json", raw_response=text[:200])
                raise OcrExtractionError("Gemini returned invalid JSON") from exc

            result = PassportOcrResult(
                last_name=data.get("last_name"),
                first_name=data.get("first_name"),
                middle_name=data.get("middle_name"),
            )

            if not result.full_name():
                raise OcrExtractionError("No name fields extracted")

            logger.info("gemini_extracted", full_name=result.full_name())
            return result
