"""Room translation — one line, one call, one narrow port (T34).

A lab holds one Uzbek room and one Russian room, and every human word has to
reach both. That is the whole job: text in one language, the same text in the
other. The port is a single method so a second engine can replace this one
without the mirror learning anything about either.

`None` is the failure vocabulary. The mirror answers it by posting the ORIGINAL
words and paging — a translation nobody could produce must never become a
message nobody receives.

The client retries 408/429/5xx natively (`build_gemini_client`'s
`HttpRetryOptions`), so nothing here is stamina-wrapped (`error-handling.md` §4:
never stack a retry on an SDK that already has one).
"""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING, Final, Protocol

import structlog
from google.genai import errors

from libs.core.uzbek_latin import guard_uzbek_latin
from libs.llm.gemini.cost import usage_to_cost
from libs.models.enums import LlmProvider, LlmPurpose, Surface
from libs.rooms.models import RoomLanguage

if TYPE_CHECKING:
    from google.genai import Client

    from libs.llm.usage import LlmUsageRecorder

logger = structlog.get_logger(__name__)

# The mirror translates one line per message and a busy room is a handful of
# lines a minute, so the cap is about protecting the shared Vertex quota from a
# burst (an operator pasting ten files at once), not about throughput.
_TRANSLATE_SEMAPHORE: Final[asyncio.Semaphore] = asyncio.Semaphore(4)

_TARGET_NAME: Final[dict[str, str]] = {
    "ru": "Russian",
    "uz": "Uzbek (Latin script)",
}


class RoomTranslator(Protocol):
    """What the mirror needs to speak a line into the other room."""

    async def translate(
        self,
        text: str,
        *,
        source: RoomLanguage,
        target: RoomLanguage,
        contact_id: int | None = None,
    ) -> str | None:
        """The line in `target`, or None when the engine could not produce it."""
        ...


def _prompt(text: str, target: RoomLanguage) -> str:
    """The whole instruction: translate, and say nothing else.

    Plain text rather than a schema — the answer IS the value, and a JSON
    wrapper would only give the model somewhere to put commentary."""
    return (
        f"Translate the following message into {_TARGET_NAME[target]}. "
        "It is a message between medical staff about a patient's tests. "
        "Keep names, numbers and units exactly as they are. "
        "Reply with the translation only, no commentary.\n\n"
        f"{text}"
    )


async def translate_line(
    client: Client,
    *,
    text: str,
    source: RoomLanguage,
    target: RoomLanguage,
    model: str,
    recorder: LlmUsageRecorder,
    contact_id: int | None,
) -> str | None:
    """One line into one language. None = the engine failed; the caller posts
    the original and pages.

    Two short circuits come BEFORE the call and both return the text unchanged,
    because in each the original already IS the answer: a room whose language
    matches the origin's, and a message with no words in it (a caption-less
    file). Neither costs a token, and neither is a failure."""
    if source == target or not text.strip():
        return text
    async with _TRANSLATE_SEMAPHORE:
        try:
            resp = await client.aio.models.generate_content(
                model=model, contents=_prompt(text, target)
            )
        except errors.APIError as exc:
            logger.warning(
                "room_translate_failed",
                source=source,
                target=target,
                contact_id=contact_id,
                code=getattr(exc, "code", None),
                error=str(exc),
            )
            return None
    breakdown = usage_to_cost(getattr(resp, "usage_metadata", None), model)
    await recorder.record(
        provider=LlmProvider.GEMINI,
        surface=Surface.LAB_OPERATOR,
        contact_id=contact_id,
        tokens_in=breakdown.prompt_tok,
        tokens_out=breakdown.candidates_tok + breakdown.thoughts_tok,
        cost_usd=breakdown.cost_usd,
        purpose=LlmPurpose.TRANSLATE,
    )
    out = (getattr(resp, "text", None) or "").strip()
    if not out:
        # A blocked or empty answer is a FAILURE, not an empty line: posting
        # nothing into the twin room would silently lose the message.
        logger.warning(
            "room_translate_failed",
            source=source,
            target=target,
            contact_id=contact_id,
            error="empty answer",
        )
        return None
    if target == "uz":
        # The Uzbek room is Latin-script; a Cyrillic answer is corrected on the
        # way out, through the same seam every other UZ surface uses.
        return guard_uzbek_latin(out, field="translation")
    return out


class GeminiTranslator:
    """The DI bundle over `translate_line` (client + model + recorder)."""

    __slots__ = ("_client", "_model", "_recorder")

    def __init__(
        self, *, client: Client, model: str, recorder: LlmUsageRecorder
    ) -> None:
        self._client = client
        self._model = model
        self._recorder = recorder

    async def translate(
        self,
        text: str,
        *,
        source: RoomLanguage,
        target: RoomLanguage,
        contact_id: int | None = None,
    ) -> str | None:
        """Delegate — one call, one llm_usage row, None on failure."""
        return await translate_line(
            self._client,
            text=text,
            source=source,
            target=target,
            model=self._model,
            recorder=self._recorder,
            contact_id=contact_id,
        )
