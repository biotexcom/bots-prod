"""ClaudeVisionReader — the FALLBACK VisionReader adapter (1a design §2.1/§4.3).

Today's Opus-vision path, reached only when the Gemini primary returns
`unreadable`. Reads the file from a local disk path (downloading the `gs://`
object first if needed), montaging a `video/*` file into a single JPEG (the
montage lives ONLY here now — Gemini reads video natively). `StreamEvent` carries
no token counts, so the `llm_usage` row records tokens=0 (the row EXISTS →
100 % "row-per-call"); real Claude token accounting is a documented follow-up
(Clarify D5). A stream error / VideoExtractError → a structured `unreadable`.
"""

from __future__ import annotations

import contextlib
import tempfile
from pathlib import Path
from typing import TYPE_CHECKING
from uuid import uuid4

import structlog

from libs.llm.engine.document_reader import DocumentFacts, parse_document_reply
from libs.models.enums import LlmProvider
from libs.vision.frames import VideoExtractError, extract_montage

if TYPE_CHECKING:
    from libs.llm.engine.claude_process_manager import ClaudeProcessManager
    from libs.llm.usage import LlmUsageRecorder
    from libs.storage.blob import BlobStore
    from libs.vision.reader import FileRef

logger = structlog.get_logger(__name__)


class ClaudeVisionReader:
    __slots__ = ("_blob", "_manager", "_recorder")

    def __init__(
        self,
        *,
        manager: ClaudeProcessManager,
        blob: BlobStore,
        recorder: LlmUsageRecorder,
    ) -> None:
        self._manager = manager
        self._blob = blob
        self._recorder = recorder

    async def read(
        self,
        *,
        ref: FileRef,
        prompt: str,
        telegram_id: int,
        contact_id: int | None,
        surface: str,
    ) -> DocumentFacts:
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
                    return DocumentFacts(doc_type="unreadable", parse_ok=False)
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

            answer, error_text = await self._run(telegram_id, prompt, input_path)
        except VideoExtractError as exc:
            logger.warning(
                "vision_claude_montage_failed", tid=telegram_id, error=str(exc)
            )
            return DocumentFacts(doc_type="unreadable", parse_ok=False, raw=str(exc))
        finally:
            for path in (scratch, montage):
                if path is not None:
                    with contextlib.suppress(OSError):
                        path.unlink()

        await self._record(contact_id=contact_id, surface=surface)

        if error_text and not answer:
            logger.warning(
                "vision_claude_stream_error", tid=telegram_id, error=error_text
            )
            return DocumentFacts(doc_type="unreadable", parse_ok=False, raw=error_text)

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
        self, telegram_id: int, prompt: str, input_path: Path
    ) -> tuple[str, str]:
        full_prompt = f"{prompt}\n\nThe file to read is on disk at: {input_path}"
        answer = ""
        error_text = ""
        async with contextlib.aclosing(
            self._manager.send(telegram_id, full_prompt, remember=False)
        ) as stream:
            async for ev in stream:
                if ev.kind == "end":
                    answer = ev.text
                elif ev.kind == "error":
                    error_text = ev.text
        return answer, error_text

    async def _record(self, *, contact_id: int | None, surface: str) -> None:
        # StreamEvent exposes no token counts (Clarify D5) → tokens=0 row so the
        # 100 % "row-per-call" invariant still holds; real accounting = follow-up.
        logger.warning("llm_usage_claude_tokens_unavailable", surface=surface)
        await self._recorder.record(
            provider=LlmProvider.CLAUDE.value,
            surface=surface,
            contact_id=contact_id,
            tokens_in=0,
            tokens_out=0,
            cost_usd=0.0,
            purpose="vision_fallback",
        )
