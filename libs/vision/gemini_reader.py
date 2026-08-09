"""GeminiVisionReader — the PRIMARY VisionReader adapter (1a design §2.1/§4.2).

Reads a `gs://` object natively on Vertex (`Part.from_uri`) — no bytes ever flow
through the process, so an 8-14 min 1 GB ultrasound clip is read in place.
Safety is OFF (medical content is neutral extraction, never "diagnose"). The
model's free JSON is parsed by the shared `parse_document_reply`. Every call that
returns a RESPONSE (success or SAFETY-blocked) writes one `llm_usage` row from its
`usage_metadata`; an `errors.APIError` (retries exhausted) has no response and no
usage to record → no row. Empty / SAFETY-blocked / API-error → a structured
`unreadable` fact (the fallback signal — `DocumentReaderService` then tries the
Claude adapter), never a silent empty success.
"""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING, Final

import structlog
from google.genai import errors, types

from libs.llm.engine.document_reader import DocumentFacts, parse_document_reply
from libs.llm.gemini.cost import usage_to_cost
from libs.models.enums import LlmProvider, LlmPurpose, Surface
from libs.vision.errors import InfraErrorCause
from libs.vision.prompt import NEUTRAL_VISION_PROMPT

if TYPE_CHECKING:
    from google.genai import Client

    from libs.llm.usage import LlmUsageRecorder
    from libs.vision.reader import FileRef

logger = structlog.get_logger(__name__)

# Bounded concurrency for the heavy vision reads. A plain module-level semaphore
# (NOT an injected distinct pool type like ClaudePool/LabPool): the Claude pools
# are separate injected TYPES only because the lab-operator NESTS read_file inside
# its own loop, so one shared semaphore would self-deadlock (DI §15). This Gemini
# reader does NOT nest — it makes one flat HTTP call — so it has no deadlock risk
# and needs no injection seam. The classifier (1d §D-4.11) is a 2nd consumer but
# intentionally SHARES this module-level semaphore rather than promoting it — a
# shared flat cap is deadlock-safe. Promote to an injected pool only if a future
# surface needs per-env tuning or nesting.
GEMINI_VISION_SEMAPHORE = asyncio.Semaphore(2)

# Lab intake gets its OWN, wider crane (owner 2026-08-09; widened 10→30 owner
# 2026-08-10): a girl's whole pack must read in ONE wave — pack wall-time then
# equals one slowest read (~30-40 s). Vertex runs dynamic shared quota (no
# fixed RPM to hit) and the client retries pushback natively. A separate
# semaphore (not a widened shared one) keeps the manager/doctor pace
# untouched — their surfaces still share the 2-wide cap above.
LAB_GEMINI_VISION_SEMAPHORE = asyncio.Semaphore(30)


def vision_semaphore_for(surface: Surface | None) -> asyncio.Semaphore:
    """The read/classify crane for a surface: lab-operator reads run 10-wide,
    every other surface shares the flat 2-wide cap."""
    if surface is Surface.LAB_OPERATOR:
        return LAB_GEMINI_VISION_SEMAPHORE
    return GEMINI_VISION_SEMAPHORE


# Safety OFF ×4 (foundation §7): medical images are neutral clinical data.
_OFF_CATEGORIES: tuple[str, ...] = (
    "HARM_CATEGORY_HATE_SPEECH",
    "HARM_CATEGORY_DANGEROUS_CONTENT",
    "HARM_CATEGORY_HARASSMENT",
    "HARM_CATEGORY_SEXUALLY_EXPLICIT",
)

# A candidate finishing for any of these = a content block → fallback signal (D6).
_BLOCK_FINISH: frozenset[str] = frozenset(
    {
        "SAFETY",
        "RECITATION",
        "PROHIBITED_CONTENT",
        "SPII",
        "BLOCKLIST",
        "IMAGE_SAFETY",
        "IMAGE_PROHIBITED_CONTENT",
    }
)


def _finish_name(candidate: object) -> str:
    fr = getattr(candidate, "finish_reason", None)
    if fr is None:
        return ""
    return str(getattr(fr, "name", fr))


def _is_blocked(resp: object) -> bool:
    candidates = getattr(resp, "candidates", None) or []
    if not candidates:
        return True
    if _finish_name(candidates[0]) in _BLOCK_FINISH:
        return True
    feedback = getattr(resp, "prompt_feedback", None)
    if feedback is not None and getattr(feedback, "block_reason", None):
        return True
    return not (getattr(resp, "text", None) or "").strip()


# Owner 2026-08-10 (video-speed): the economy mode FAILED its first live A/B
# the same night — at LOW + 0.5 fps the eye returned an ultrasound with NO
# organs (nothing to file), and the retry read looped into a 63k-token answer.
# OFF until an offline A/B over a clip corpus proves it (backlog
# lab-adhoc-hardening (п)); the knobs stay wired behind this flag. The same
# night the FULL-quality read of the sibling clip filed all five zones.
_VIDEO_ECONOMY: Final[bool] = False
_VIDEO_FPS: Final[float] = 0.5

# The runaway-answer cap. 8192 proved TOO LOW the same night it shipped — the
# long blanks (ОАК table, cytology, a handwritten anketa page) transcribe past
# 8k and were truncated into «could not read» (three live casualties within an
# hour). 20k = ~2x the longest real transcription, while a looping degenerate
# answer still dies 3x cheaper than the 63k glitch that motivated the cap.
_MAX_READ_OUTPUT_TOKENS: Final[int] = 20_000


class GeminiVisionReader:
    __slots__ = ("_client", "_model", "_recorder")

    def __init__(
        self, *, client: Client, model: str, recorder: LlmUsageRecorder
    ) -> None:
        self._client = client
        self._model = model
        self._recorder = recorder

    async def read(
        self,
        *,
        ref: FileRef,
        prompt: str,
        telegram_id: int,
        contact_id: int | None,
        surface: Surface,
        response_schema: types.Schema | None = None,
    ) -> DocumentFacts:
        logger.info(
            "vision_gemini_started",
            tid=telegram_id,
            contact_id=contact_id,
            surface=surface,
            provider=LlmProvider.GEMINI.value,
            mime=ref.mime,
        )
        if ref.gs_uri is None:
            # Gemini reads ONLY from gs://; a missing URI (GCS upload failed) =
            # this adapter cannot run → fallback signal (the Claude adapter reads
            # the local_path instead).
            logger.warning("vision_gemini_no_gs_uri", tid=telegram_id, surface=surface)
            # NOT infra (§D-4.14): the re-upload job heals a NULL gs_uri.
            return DocumentFacts.unreadable()
        is_video = _VIDEO_ECONOMY and ref.mime.startswith("video/")
        file_part = types.Part.from_uri(file_uri=ref.gs_uri, mime_type=ref.mime)
        if is_video:
            # Owner 2026-08-10 (video-speed): an ultrasound sweep is slow,
            # grayscale and watched by the DOCTOR himself — the eye only names
            # organs and gross findings, a COARSE task. Half a frame per second
            # keeps every scene of a sweep while cutting frame tokens ~2×.
            file_part.video_metadata = types.VideoMetadata(fps=_VIDEO_FPS)
        contents: list[types.PartUnion] = [
            file_part,
            f"{NEUTRAL_VISION_PROMPT}\n\n{prompt}",
        ]
        config = types.GenerateContentConfig(
            response_mime_type="application/json",
            # lab-one §4.23: an enum-constrained `doc_type` when the caller asks
            # for one. Only the ROUTING field is constrained — the transcription
            # stays free-form, or the eye would drop what it actually read.
            response_schema=response_schema,
            # vision-speed: extraction is verbatim by definition — a sampled
            # temperature only invents variants of a printed value.
            temperature=0,
            max_output_tokens=_MAX_READ_OUTPUT_TOKENS,
            # Owner 2026-08-10 (video-speed): LOW tokenizes a video frame at 66
            # tokens instead of 258 — ~3× fewer tokens and a visibly faster
            # read. VIDEO ONLY: document/photo pages carry small print the eye
            # must transcribe verbatim, so they keep full resolution.
            media_resolution=(
                types.MediaResolution.MEDIA_RESOLUTION_LOW if is_video else None
            ),
            safety_settings=[
                types.SafetySetting(category=c, threshold="OFF")
                for c in _OFF_CATEGORIES
            ],
        )
        try:
            async with vision_semaphore_for(surface):
                resp = await self._client.aio.models.generate_content(
                    model=self._model, contents=contents, config=config
                )
        except errors.APIError as exc:
            # The client already retried 408/429/5xx natively (HttpRetryOptions);
            # reaching here = retries exhausted → fallback signal, never a crash.
            logger.warning(
                "vision_gemini_api_error",
                tid=telegram_id,
                surface=surface,
                code=getattr(exc, "code", None),
                error=str(exc),
            )
            return DocumentFacts.unreadable(
                cause=InfraErrorCause.GEMINI_API, raw=str(exc)
            )

        await self._record_usage(resp, contact_id=contact_id, surface=surface)

        if _is_blocked(resp):
            logger.warning(
                "vision_gemini_blocked",
                tid=telegram_id,
                surface=surface,
                finish=_finish_name((getattr(resp, "candidates", None) or [None])[0]),
            )
            return DocumentFacts.unreadable(
                cause=InfraErrorCause.GEMINI_BLOCKED,
                raw=getattr(resp, "text", "") or "",
            )

        facts = parse_document_reply(resp.text or "")
        logger.info(
            "vision_gemini_completed",
            tid=telegram_id,
            contact_id=contact_id,
            surface=surface,
            provider=LlmProvider.GEMINI.value,
            doc_type=facts.doc_type,
            parse_ok=facts.parse_ok,
        )
        return facts

    async def _record_usage(
        self, resp: object, *, contact_id: int | None, surface: Surface
    ) -> None:
        usage = getattr(resp, "usage_metadata", None)
        breakdown = usage_to_cost(usage, self._model)
        await self._recorder.record(
            provider=LlmProvider.GEMINI,
            surface=surface,
            contact_id=contact_id,
            tokens_in=breakdown.prompt_tok,
            tokens_out=breakdown.candidates_tok + breakdown.thoughts_tok,
            cost_usd=breakdown.cost_usd,
            purpose=LlmPurpose.VISION,
        )
