"""GeminiLLMNormalizer -- bilingual normalization via Gemini Flash-Lite.

One structured-output call returns both ru + uz versions in a single
pass. Stamina handles retries; graceful degradation falls back to the
original text with `llm_failed=True` so consumers can render the
manual-fallback UX instead of showing an "error" screen.

See architecture.md §3.12 for the full rationale (Flash-Lite selection,
peer-reviewed uz quality discussion).
"""

from __future__ import annotations

import asyncio
from typing import Literal

import httpx
import pydantic
import stamina
import structlog
from google import genai
from google.genai import errors as genai_errors
from google.genai import types

from potential.models.llm import NormalizedPair, NormalizedResult

logger = structlog.get_logger(__name__)


_SYSTEM_PROMPT = """\
You normalize medical / everyday short phrases for a Russian/Uzbek bilingual
chatbot. The user writes in either Russian or Uzbek. Return JSON with exactly
two fields:
  - "ru": the phrase in grammatically correct Russian
  - "uz": the phrase in grammatically correct Uzbek (prefer Siz -- formal
    address -- in medical context)
Do not add extra commentary. If the input is gibberish, return the cleanest
interpretation you can produce.
"""

_SHORT_SYSTEM_PROMPT = """\
You compress a short medical/everyday phrase to a maximum of 20 characters
(letters / digits / spaces only — no quotes, no punctuation chains). Return
JSON with two fields:
  - "ru": Russian variant, 20 chars or less, lowercase noun phrase
  - "uz": Uzbek variant, 20 chars or less, lowercase noun phrase

Examples:
  IN: "ходит на курсы массажа"  → {"ru": "массаж", "uz": "massaj"}
  IN: "лежит в больнице"        → {"ru": "в больнице", "uz": "kasalxonada"}
  IN: "у нас гости из Самарканда" → {"ru": "гости", "uz": "mehmonlar"}

Do not add commentary. Hard cap: 20 chars per field.
"""

_SHORT_MAX = 20


class GeminiLLMNormalizer:
    """Gemini Flash-Lite adapter implementing `LLMNormalizer` Protocol.

    Concrete Strategy -- swappable per architecture §14.4 fallback plan.
    """

    _client: genai.Client
    _model_name: str
    _semaphore: asyncio.Semaphore

    __slots__ = ("_client", "_model_name", "_semaphore")

    def __init__(
        self,
        *,
        api_key: str,
        model_name: str = "gemini-2.5-flash-lite",
        max_concurrency: int = 5,
    ) -> None:
        if not api_key:
            msg = "GeminiLLMNormalizer requires a non-empty Gemini API key"
            raise ValueError(msg)
        self._client = genai.Client(api_key=api_key)
        self._model_name = model_name
        # Bounded concurrency -- matches libs/ocr/gemini_service.py (5). Prevents
        # a stampede when many trainees type into 12 flow instances at once.
        self._semaphore = asyncio.Semaphore(max_concurrency)

    async def normalize_bilingual(
        self,
        text: str,
        *,
        source_lang: Literal["ru", "uz"],
    ) -> NormalizedResult:
        stripped = text.strip()
        if not stripped:
            # Fast-path -- nothing to normalize; UI will show an empty input
            # error to the trainee before ever reaching save.
            return NormalizedResult(
                reason_ru="",
                reason_uz="",
                original_lang=source_lang,
                normalized_by_llm=False,
                llm_failed=False,
            )

        started = asyncio.get_running_loop().time()
        try:
            pair = await self._call_with_retry(stripped, source_lang=source_lang)
        except asyncio.CancelledError:
            raise
        except (
            httpx.HTTPError,
            TimeoutError,
            genai_errors.APIError,
            pydantic.ValidationError,
        ) as e:
            # We are the terminal handler for LLM failures -- log with
            # traceback (picked up by TelegramErrorHandler per
            # error-handling.md §3) then return a degraded result. We DO NOT
            # raise LLMApiError because the architecture (§3.12) mandates
            # graceful degradation: the trainee sees the llm_failed UI branch
            # and continues with their own text. Consumer reads
            # `result.llm_failed` to branch -- this is not a "silent default",
            # the flag is part of the contract.
            logger.exception(
                "llm_failed",
                error=type(e).__name__,
                text_length=len(stripped),
                source_lang=source_lang,
            )
            return NormalizedResult(
                reason_ru=text,
                reason_uz=text,
                original_lang=source_lang,
                normalized_by_llm=False,
                llm_failed=True,
            )
        else:
            latency_ms = int((asyncio.get_running_loop().time() - started) * 1000)
            logger.info(
                "llm_call_succeeded",
                text_length=len(stripped),
                original_lang=source_lang,
                latency_ms=latency_ms,
            )
            return NormalizedResult(
                reason_ru=pair.ru,
                reason_uz=pair.uz,
                original_lang=source_lang,
                normalized_by_llm=True,
                llm_failed=False,
            )

    async def normalize_short(
        self,
        text: str,
        *,
        source_lang: Literal["ru", "uz"],
    ) -> NormalizedResult:
        """Phase S11 — Track C list-summary normalizer.

        Returns ru/uz variants both ≤ 20 chars (post-LLM clamp + rstrip
        protects against PM-S11-2 hallucinations). Same graceful-fallback
        contract as `normalize_bilingual`: on failure, returns
        `original[:20]` for both languages with `llm_failed=True`.
        """
        stripped = text.strip()
        if not stripped:
            return NormalizedResult(
                reason_ru="",
                reason_uz="",
                original_lang=source_lang,
                normalized_by_llm=False,
                llm_failed=False,
            )

        started = asyncio.get_running_loop().time()
        try:
            pair = await self._call_with_retry(
                stripped,
                source_lang=source_lang,
                system_prompt=_SHORT_SYSTEM_PROMPT,
            )
        except asyncio.CancelledError:
            raise
        except (
            httpx.HTTPError,
            TimeoutError,
            genai_errors.APIError,
            pydantic.ValidationError,
        ) as e:
            logger.exception(
                "llm_short_failed",
                error=type(e).__name__,
                text_length=len(stripped),
                source_lang=source_lang,
            )
            fallback = stripped[:_SHORT_MAX].rstrip()
            return NormalizedResult(
                reason_ru=fallback,
                reason_uz=fallback,
                original_lang=source_lang,
                normalized_by_llm=False,
                llm_failed=True,
            )
        else:
            latency_ms = int((asyncio.get_running_loop().time() - started) * 1000)
            logger.info(
                "llm_short_call_succeeded",
                text_length=len(stripped),
                original_lang=source_lang,
                latency_ms=latency_ms,
            )
            return NormalizedResult(
                reason_ru=pair.ru[:_SHORT_MAX].rstrip(),
                reason_uz=pair.uz[:_SHORT_MAX].rstrip(),
                original_lang=source_lang,
                normalized_by_llm=True,
                llm_failed=False,
            )

    async def _call_with_retry(
        self,
        text: str,
        *,
        source_lang: Literal["ru", "uz"],
        system_prompt: str | None = None,
    ) -> NormalizedPair:
        # stamina.retry_context gives us per-attempt visibility -- we log each
        # retry at WARNING with attempt number. The last failed attempt
        # re-raises naturally, caught by `normalize_bilingual`.
        retryable = (
            httpx.ConnectError,
            httpx.ReadTimeout,
            httpx.TimeoutException,
            httpx.HTTPStatusError,
            TimeoutError,
            genai_errors.APIError,
            # PM-S3-3: schema-mode failure -> retry (SDK occasional drift).
            pydantic.ValidationError,
        )
        async for attempt in stamina.retry_context(
            on=retryable,
            attempts=3,
            timeout=10,
            wait_initial=0.5,
            wait_max=4.0,
        ):
            with attempt:
                if attempt.num > 1:
                    logger.warning(
                        "llm_call_retried",
                        attempt=attempt.num,
                    )
                config = types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_schema=NormalizedPair,
                    system_instruction=system_prompt or _SYSTEM_PROMPT,
                )
                contents = f"source_lang={source_lang}\n---\n{text}"
                async with self._semaphore:
                    response = await self._client.aio.models.generate_content(
                        model=self._model_name,
                        contents=contents,
                        config=config,
                    )
                parsed = getattr(response, "parsed", None)
                if isinstance(parsed, NormalizedPair):
                    return parsed
                raw = response.text or ""
                return NormalizedPair.model_validate_json(raw)
        # unreachable -- retry_context raises on exhaustion
        msg = "retry_context exited without resolving"
        raise RuntimeError(msg)
