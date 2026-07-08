"""DI for the conduit vision service (1a design §2.1/§2.6) — REPLACES the old
`DocumentReaderProvider`.

`DocumentReaderService` keeps its external contract but now delegates to a
`VisionReader` port: `GeminiVisionReader` (primary, reads gs:// natively on
Vertex) with a `ClaudeVisionReader` fallback (today's Opus document-reader
manager + the ffmpeg montage). Fail-loud on empty Gemini project (via
`build_gemini_client`) or an empty document-reader brain dir.
"""

from __future__ import annotations

from dishka import Provider, Scope, provide
from redis.asyncio import Redis

from libs.core.config import Settings
from libs.files.repo import FilesRepository
from libs.llm.engine.claude_pool import LabPool
from libs.llm.engine.claude_process_manager import ClaudeProcessManager
from libs.llm.engine.document_reader import DocumentReaderService
from libs.llm.engine.normalizer_surface import (
    SURFACES,
    build_document_reader_config,
    register_surface,
)
from libs.llm.gemini.client import build_gemini_client
from libs.llm.usage import LlmUsageRecorder
from libs.models.enums import Surface
from libs.storage.blob import BlobStore
from libs.vision.claude_reader import ClaudeVisionReader
from libs.vision.escalation import VisionEscalator
from libs.vision.gemini_reader import GeminiVisionReader


class VisionProvider(Provider):
    scope = Scope.APP

    @provide
    def document_reader_service(
        self,
        settings: Settings,
        lab_pool: LabPool,
        files_repo: FilesRepository,
        blob: BlobStore,
        recorder: LlmUsageRecorder,
        redis: Redis,
    ) -> DocumentReaderService:
        # Primary — Gemini native gs:// vision. build_gemini_client fail-fasts on
        # empty project / creds (DI §15).
        gemini_client = build_gemini_client(settings)
        primary = GeminiVisionReader(
            client=gemini_client, model=settings.gemini_model, recorder=recorder
        )

        # Fallback — today's Opus document-reader manager (the old provider's
        # build), now wrapped by ClaudeVisionReader (montage lives here).
        brain_dir = settings.document_reader_project_path
        if not brain_dir:
            raise ValueError(
                "document_reader_project_path is empty — set "
                "DOCUMENT_READER_PROJECT_PATH to the document-reader brain bundle"
            )
        cfg = build_document_reader_config(brain_dir=brain_dir, lab_pool=lab_pool)
        if Surface.DOCUMENT_READER not in SURFACES:
            register_surface(cfg)
        manager = ClaudeProcessManager(
            cwd=cfg.brain_dir,
            brain_dir=cfg.brain_dir,
            common=cfg.common,
            disallowed_tools=cfg.disallowed_tools,
            tools=cfg.tools,
            model=cfg.model,  # sonnet — fix-2b §4.1: Claude-side vision runs Sonnet 5
            session_store=None,  # memory-less one-shot (cfg.memory is False)
            pool=cfg.pool,
        )
        # Claude fallback does NOT record llm_usage — only Gemini is accounted
        # (owner decision 2026-07-03).
        fallback = ClaudeVisionReader(manager=manager, blob=blob)

        return DocumentReaderService(
            primary=primary,
            fallback=fallback,
            files_repo=files_repo,
            # 1d Task 19 (C21): kill-switch + throttled topic pager.
            redis=redis,
            escalator=VisionEscalator(redis),
        )
