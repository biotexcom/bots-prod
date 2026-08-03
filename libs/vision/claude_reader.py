"""ClaudeVisionReader — the Claude-side VisionReader adapter (1a design §2.1/§4.3).

The Sonnet 5 vision path (fix-2b §4.1), reached per the per-read route
(fix-2b §4.2) — primary for a PASSPORT label on ANY surface, and for anything
without a usable label on the manager surface; the fallback everywhere else.
Reads the file from a local disk path (downloading the `gs://` object first if
needed), montaging a `video/*` file into a single JPEG. Video always routes to
Gemini FIRST (it reads video natively), so the montage runs only when this
reader is the fallback — but it lives ONLY here. Claude usage is NOT recorded to
`llm_usage`: only the Gemini eye is accounted, whichever eye the route made
primary (owner decision 2026-07-03; `StreamEvent` carries no token counts
anyway). A stream error / VideoExtractError → a structured `unreadable`.
"""

from __future__ import annotations

import contextlib
import tempfile
from pathlib import Path
from typing import TYPE_CHECKING, Literal
from uuid import uuid4

import structlog
from google.api_core.exceptions import GoogleAPIError
from google.auth.exceptions import GoogleAuthError

from libs.llm.engine.claude_process_manager import MediaAttachment
from libs.llm.engine.document_reader import DocumentFacts, parse_document_reply
from libs.models.enums import LlmProvider, Surface
from libs.templates.claude_banners import ClaudeBannerTemplates
from libs.vision.errors import InfraErrorCause
from libs.vision.frames import VideoExtractError, extract_montage
from libs.vision.prompt import NEUTRAL_VISION_PROMPT

if TYPE_CHECKING:
    from google.genai import types

    from libs.llm.engine.claude_process_manager import ClaudeProcessManager
    from libs.storage.blob import BlobStore
    from libs.vision.reader import FileRef

logger = structlog.get_logger(__name__)

# fix-4 §4.5б size guard — below the Messages API caps (~3.75 MB/image raw,
# 32 MB/request): an oversized block would 400 and reproduce the exact
# false-«unreadable» class this fixes (grill §5.2). Over the guard → the
# agentic disk-path degradation (healed by add_dirs, §4.5а).
_MAX_IMAGE_BYTES = 3_500_000
_MAX_PDF_BYTES = 30_000_000


def _media_for(mime: str, input_path: Path, telegram_id: int) -> MediaAttachment | None:
    kind: Literal["image", "document"]
    if mime == "application/pdf":
        limit, kind = _MAX_PDF_BYTES, "document"
    elif mime.startswith("image/"):
        limit, kind = _MAX_IMAGE_BYTES, "image"
    else:
        return None
    try:
        size = input_path.stat().st_size
        if size > limit:
            logger.warning(
                "vision_claude_media_too_large",
                tid=telegram_id,
                mime=mime,
                size=size,
                limit=limit,
            )
            return None
        data = input_path.read_bytes()
    except OSError as exc:
        # The vision contract never crashes into read_file — a vanished /
        # unreadable scratch file degrades to the agentic path (whose own
        # failure surfaces as a structured `unreadable`).
        logger.warning(
            "vision_claude_media_read_failed", tid=telegram_id, error=str(exc)
        )
        return None
    return MediaAttachment(data=data, media_type=mime, kind=kind)


class ClaudeVisionReader:
    __slots__ = ("_blob", "_manager")

    def __init__(self, *, manager: ClaudeProcessManager, blob: BlobStore) -> None:
        self._manager = manager
        self._blob = blob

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
        # lab-one §4.23: accepted and IGNORED — a response schema is a Gemini
        # generate-content feature; the Claude eye keeps the Protocol satisfied
        # so a caller never has to ask which adapter it is talking to.
        del response_schema
        logger.info(
            "vision_claude_started",
            tid=telegram_id,
            contact_id=contact_id,
            surface=surface,
            provider=LlmProvider.CLAUDE.value,
            mime=ref.mime,
        )
        scratch: Path | None = None
        montage: Path | None = None
        try:
            local = ref.local_path
            if local is None:
                if ref.gs_uri is None:
                    logger.warning("vision_claude_no_source", tid=telegram_id)
                    return DocumentFacts.unreadable()
                scratch = Path(tempfile.gettempdir()) / f"vision_{uuid4().hex}"
                await self._blob.download(ref.gs_uri, scratch)
                local = scratch

            if ref.mime.startswith("video/"):
                logger.info("vision_montage_started", tid=telegram_id)
                montage = await extract_montage(local)
                logger.info(
                    "vision_montage_completed",
                    tid=telegram_id,
                    montage_bytes=montage.stat().st_size,
                )
                input_path = montage
            else:
                input_path = local

            input_mime = "image/jpeg" if ref.mime.startswith("video/") else ref.mime
            answer, error_text = await self._run(
                telegram_id, prompt, input_path, input_mime
            )
        except VideoExtractError as exc:
            logger.warning(
                "vision_claude_montage_failed", tid=telegram_id, error=str(exc)
            )
            return DocumentFacts.unreadable(raw=str(exc))
        except (GoogleAPIError, GoogleAuthError) as exc:
            # A transient GCS download failure (both DISJOINT families — a
            # GoogleAuthError like RefreshError is NOT a GoogleAPIError subclass)
            # must NOT escape this layer: the whole vision path is contracted to
            # return a structured `unreadable`, never crash into the read_file tool.
            logger.warning(
                "vision_claude_download_failed", tid=telegram_id, error=str(exc)
            )
            return DocumentFacts.unreadable(raw=str(exc))
        finally:
            for path in (scratch, montage):
                if path is not None:
                    with contextlib.suppress(OSError):
                        path.unlink()

        if error_text and not answer:
            logger.warning(
                "vision_claude_stream_error", tid=telegram_id, error=error_text
            )
            # §D-4.14: map the stream error through the shared classifier —
            # credit/auth are the "serious → immediately" causes.
            category = ClaudeBannerTemplates.classify_error(error_text).category
            cause = {
                "credit_limit": InfraErrorCause.CREDIT,
                "auth": InfraErrorCause.AUTH,
            }.get(category, InfraErrorCause.CLAUDE_STREAM)
            return DocumentFacts.unreadable(cause=cause, raw=error_text)

        facts = parse_document_reply(answer)
        logger.info(
            "vision_claude_completed",
            tid=telegram_id,
            contact_id=contact_id,
            surface=surface,
            provider=LlmProvider.CLAUDE.value,
            doc_type=facts.doc_type,
            parse_ok=facts.parse_ok,
        )
        return facts

    async def _run(
        self, telegram_id: int, prompt: str, input_path: Path, mime: str
    ) -> tuple[str, str]:
        media = _media_for(mime, input_path, telegram_id)
        base = f"{NEUTRAL_VISION_PROMPT}\n\n{prompt}"
        full_prompt = (
            base
            if media is not None
            else f"{base}\n\nThe file to read is on disk at: {input_path}"
        )
        logger.info(
            "vision_claude_input_mode",
            tid=telegram_id,
            mode="media" if media is not None else "agentic",
            mime=mime,
        )
        answer = ""
        error_text = ""
        async with contextlib.aclosing(
            self._manager.send(telegram_id, full_prompt, remember=False, media=media)
        ) as stream:
            async for ev in stream:
                if ev.kind == "end":
                    answer = ev.text
                elif ev.kind == "error":
                    error_text = ev.text
        return answer, error_text
