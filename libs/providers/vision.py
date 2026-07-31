"""DI for the conduit vision service (1a design §2.1/§2.6) — REPLACES the old
`DocumentReaderProvider`.

`DocumentReaderService` keeps its external contract but routes per read (mime →
label → surface, fix-2b §4.2): it holds BOTH `VisionReader` adapters —
`GeminiVisionReader` (reads gs:// natively on Vertex) and `ClaudeVisionReader`
(the Sonnet 5 document-reader manager + the ffmpeg montage; reads a PASSPORT
label first on any surface, and anything unlabeled on the manager surface).
Fail-loud on empty Gemini project (via
`build_gemini_client`) or an empty document-reader brain dir.
"""

from __future__ import annotations

import tempfile

from dishka import Provider, Scope, provide
from redis.asyncio import Redis

from libs.core.config import Settings
from libs.files.repo import FilesRepository
from libs.llm.capture.recorder import DialogRecorder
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
from libs.vision.prefetch import VisionPrefetchService
from libs.vision.transcribe import AudioTranscriber


def vision_add_dirs(settings: Settings) -> tuple[str, ...]:
    """The dirs the Claude eye must be able to Read (fix-4 §4.5а): the
    gs://-download scratch + montage home (tempdir), and the local Bot API
    server's on-disk file store when one is configured. Settings-derived —
    a hardcoded path here re-creates the permission-denial disease the
    moment a file home moves (grill §5.3a)."""
    dirs = [tempfile.gettempdir()]
    if settings.lab.bot_api_base_url:
        dirs.append(str(settings.lab.bot_api_work_dir))
    return tuple(dirs)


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
        dialog_recorder: DialogRecorder,
    ) -> DocumentReaderService:
        # The Gemini eye — native gs:// vision. build_gemini_client fail-fasts on
        # empty project / creds (DI §15).
        gemini_client = build_gemini_client(settings)
        gemini_reader = GeminiVisionReader(
            client=gemini_client, model=settings.gemini_model, recorder=recorder
        )

        # The Claude eye (Sonnet 5) — the document-reader manager wrapped by
        # ClaudeVisionReader (the montage lives here). Per fix-2b §4.2 it reads a
        # PASSPORT label first on any surface; video always routes to Gemini
        # first, so the ffmpeg montage runs only when Claude is the fallback.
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
            add_dirs=vision_add_dirs(settings),
            recorder=dialog_recorder,
            surface=Surface.DOCUMENT_READER,
        )
        # The Claude eye does NOT record llm_usage — only Gemini is accounted
        # (owner decision 2026-07-03).
        claude_reader = ClaudeVisionReader(manager=manager, blob=blob)

        return DocumentReaderService(
            gemini=gemini_reader,
            claude=claude_reader,
            files_repo=files_repo,
            # 1d Task 19 (C21): kill-switch + throttled topic pager.
            redis=redis,
            escalator=VisionEscalator(redis),
        )

    @provide(scope=Scope.APP)
    def vision_prefetch(self, reader: DocumentReaderService) -> VisionPrefetchService:
        """The capture-time speculative read registry (vision-speed §4.6). APP
        scope: one registry per process, shared by the dialog that starts a read
        and the tool that claims it. `VisionProvider` is already listed in
        `get_libs_providers()` — no new registration line is needed."""
        return VisionPrefetchService(reader)

    @provide(scope=Scope.APP)
    def transcriber(
        self, settings: Settings, recorder: LlmUsageRecorder
    ) -> AudioTranscriber:
        """f7 §4.13: the observer's ears — voice → text on the flash model."""
        return AudioTranscriber(
            client=build_gemini_client(settings),
            model=settings.gemini_flash_model,
            recorder=recorder,
        )
