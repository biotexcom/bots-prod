"""FileClassifier — the Gemini-Flash per-file label at capture (1d §D-4.11).

Best-effort by design: out-of-enum / parse-fail / blocked / APIError all
degrade to UNCLASSIFIED with a WARNING (F4 precedent — a bad label never
pages; infra-level Gemini outages page through Task 19's escalation at ITS
layer). Bounded by GEMINI_VISION_SEMAPHORE; a successful call writes an `llm_usage`
row with `purpose=classify` (surface=DOCUMENT_READER — capture carries no
brain surface, owner re-check ⑤) so the cost slice stays visible (§D-5.10).
An `APIError` returns UNCLASSIFIED before the usage write — no response, no
row (mirrors gemini_reader).
"""

from __future__ import annotations

import json
from typing import TYPE_CHECKING

import structlog
from google.genai import errors, types

from libs.models.enums import FileCategory, LlmProvider, LlmPurpose, Surface
from libs.vision.gemini_reader import GEMINI_VISION_SEMAPHORE

if TYPE_CHECKING:
    from google.genai import Client

    from libs.llm.usage import LlmUsageRecorder

logger = structlog.get_logger(__name__)

_CATEGORIES = "|".join(
    c.value for c in FileCategory if c is not FileCategory.UNCLASSIFIED
)
# Neutral extraction prompt (foundation §7 — never "diagnose").
_PROMPT = (
    "Classify this file. Reply with ONLY a JSON object of the shape "
    f'{{"category": "<{_CATEGORIES}>"}} — no prose. '
    "passport = an identity document; analysis_form = a lab result form; "
    "conclusion = a written medical conclusion; ultrasound_video = a raw "
    "ultrasound clip; receipt = a payment receipt; screenshot = a screen "
    "photo/shot of a document; other = anything else."
)


class FileClassifier:
    __slots__ = ("_client", "_model", "_recorder")

    def __init__(
        self, *, client: Client, model: str, recorder: LlmUsageRecorder
    ) -> None:
        self._client = client
        self._model = model
        self._recorder = recorder

    async def classify(
        self, *, gs_uri: str, mime: str, contact_id: int | None
    ) -> FileCategory:
        contents: list[types.PartUnion] = [
            types.Part.from_uri(file_uri=gs_uri, mime_type=mime),
            _PROMPT,
        ]
        config = types.GenerateContentConfig(
            response_mime_type="application/json",
        )
        try:
            async with GEMINI_VISION_SEMAPHORE:
                resp = await self._client.aio.models.generate_content(
                    model=self._model, contents=contents, config=config
                )
        except errors.APIError as exc:
            # Infra pages ride Task 19's gemini escalation at the READ layer —
            # a failed LABEL is a warning, never the topic.
            logger.warning(
                "file_classify_failed",
                gs_uri=gs_uri,
                contact_id=contact_id,
                error=str(exc),
            )
            return FileCategory.UNCLASSIFIED
        await self._record_usage(resp, contact_id=contact_id)
        return self._parse(resp, gs_uri=gs_uri, contact_id=contact_id)

    def _parse(
        self, resp: object, *, gs_uri: str, contact_id: int | None
    ) -> FileCategory:
        raw = getattr(resp, "text", "") or ""
        try:
            payload = json.loads(raw)
            category = FileCategory(str(payload["category"]))
        except (ValueError, TypeError, KeyError):
            logger.warning(
                "file_classify_failed",
                gs_uri=gs_uri,
                contact_id=contact_id,
                raw=raw,
            )
            return FileCategory.UNCLASSIFIED
        logger.info(
            "file_classified",
            gs_uri=gs_uri,
            contact_id=contact_id,
            category=category.value,
        )
        return category

    async def _record_usage(self, resp: object, *, contact_id: int | None) -> None:
        from libs.llm.gemini.cost import usage_to_cost

        usage = getattr(resp, "usage_metadata", None)
        breakdown = usage_to_cost(usage, self._model)
        await self._recorder.record(
            provider=LlmProvider.GEMINI,
            surface=Surface.DOCUMENT_READER,
            contact_id=contact_id,
            tokens_in=breakdown.prompt_tok,
            tokens_out=breakdown.candidates_tok + breakdown.thoughts_tok,
            cost_usd=breakdown.cost_usd,
            purpose=LlmPurpose.CLASSIFY,
        )
