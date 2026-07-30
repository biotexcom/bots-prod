"""Audio transcription on the existing Vertex client (f7 §4.13).

The observer's ears: a doctor-topic voice/video_note becomes a text line the
conductor buffers like any other. Capability proven by the corpus spike
(2026-07-11: 8 real voice files, Gemini flash, this same Vertex account —
`others/harvest` REPORT §9). The caller degrades honestly on None (the
`[voice transcript unavailable]` line) — never a dead handler.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import structlog
from google.genai import errors, types

from libs.llm.gemini.cost import usage_to_cost
from libs.models.enums import LlmProvider, LlmPurpose, Surface

if TYPE_CHECKING:
    from google.genai import Client

    from libs.llm.usage import LlmUsageRecorder

logger = structlog.get_logger(__name__)

# Interface tokens (English, explained in the brain rules — Task 13): the brain
# reads a transcript line by this prefix; the unavailable line keeps the humans'
# thread honestly observed when transcription fails.
VOICE_TRANSCRIPT_PREFIX = "[voice transcript]"
VOICE_TRANSCRIPT_UNAVAILABLE = "[voice transcript unavailable]"

_PROMPT = (
    "Transcribe this audio verbatim in its original language (Russian, Uzbek "
    "or Ukrainian). Return ONLY the transcript text — no preamble, no notes."
)


async def transcribe_audio(
    client: Client,
    *,
    data: bytes,
    mime: str,
    model: str,
    recorder: LlmUsageRecorder,
    contact_id: int | None,
    surface: Surface,
) -> str | None:
    """The transcript text, or None on APIError / blocked / empty (the caller
    degrades honestly). One llm_usage row per response (usage_to_cost — the
    gemini_reader precedent); the client retries 408/429/5xx natively — no
    stamina wrap."""
    contents: list[types.PartUnion] = [
        types.Part.from_bytes(data=data, mime_type=mime),
        _PROMPT,
    ]
    try:
        resp = await client.aio.models.generate_content(model=model, contents=contents)
    except errors.APIError as exc:
        logger.warning(
            "transcribe_gemini_api_error",
            surface=surface,
            contact_id=contact_id,
            code=getattr(exc, "code", None),
            error=str(exc),
        )
        return None
    usage = getattr(resp, "usage_metadata", None)
    breakdown = usage_to_cost(usage, model)
    await recorder.record(
        provider=LlmProvider.GEMINI,
        surface=surface,
        contact_id=contact_id,
        tokens_in=breakdown.prompt_tok,
        tokens_out=breakdown.candidates_tok + breakdown.thoughts_tok,
        cost_usd=breakdown.cost_usd,
        purpose=LlmPurpose.TRANSCRIBE,
    )
    text = (getattr(resp, "text", None) or "").strip()
    if not text:
        logger.warning(
            "transcribe_gemini_empty", surface=surface, contact_id=contact_id
        )
        return None
    return text


class AudioTranscriber:
    """The DI bundle over `transcribe_audio` (client + model + recorder)."""

    __slots__ = ("_client", "_model", "_recorder")

    def __init__(
        self, *, client: Client, model: str, recorder: LlmUsageRecorder
    ) -> None:
        self._client = client
        self._model = model
        self._recorder = recorder

    async def transcribe(
        self, *, data: bytes, mime: str, contact_id: int | None, surface: Surface
    ) -> str | None:
        """Delegate — one call, one llm_usage row, None on failure."""
        return await transcribe_audio(
            self._client,
            data=data,
            mime=mime,
            model=self._model,
            recorder=self._recorder,
            contact_id=contact_id,
            surface=surface,
        )
