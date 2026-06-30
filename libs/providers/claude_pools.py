"""DI for per-pool Claude concurrency + the shared document-reader
(design §2/§3/§4).

Three injectable pools, each a distinct Semaphore(2) keyed by its own type so
Dishka can resolve them independently:
- `default` (DEFAULT_POOL) — every direct ClaudeProcessManager shares one cap.
- `lab` (LabPool) — the read_file / document-reader (Opus vision) spawn pool, so
  bulk reads never starve the manager normalizer.
- `lab_operator` (LabOperatorPool) — the lab-operator; MUST be a separate
  semaphore from LabPool because the operator calls read_file inside its loop
  (one shared semaphore would deadlock when both operator slots are held).
"""

from __future__ import annotations

import asyncio

from dishka import Provider, Scope, provide

from libs.core.config import Settings
from libs.llm.engine.claude_pool import (
    DEFAULT_CONCURRENCY,
    DEFAULT_POOL,
    ClaudePool,
    LabOperatorPool,
    LabPool,
)
from libs.llm.engine.claude_process_manager import ClaudeProcessManager
from libs.llm.engine.document_reader import DocumentReaderService
from libs.llm.engine.normalizer_surface import (
    SURFACES,
    build_document_reader_config,
    register_surface,
)
from libs.models.enums import Surface


class ClaudePoolProvider(Provider):
    scope = Scope.APP

    @provide
    def default_pool(self) -> ClaudePool:
        # The shared default cap — same object every direct caller already uses.
        return DEFAULT_POOL

    @provide
    def lab_pool(self) -> LabPool:
        # The reader pool (Opus read_file spawns). Bulk reads never starve the
        # manager normalizer (separate semaphore).
        return LabPool("lab", asyncio.Semaphore(DEFAULT_CONCURRENCY))

    @provide
    def lab_operator_pool(self) -> LabOperatorPool:
        # The lab-operator pool — distinct from LabPool (read_file nesting).
        return LabOperatorPool("lab_operator", asyncio.Semaphore(DEFAULT_CONCURRENCY))


class DocumentReaderProvider(Provider):
    scope = Scope.APP

    @provide
    def document_reader_service(
        self, settings: Settings, lab_pool: LabPool
    ) -> DocumentReaderService:
        brain_dir = settings.document_reader_project_path
        if not brain_dir:
            # Fail loudly at resolution (cf. ClaudeSonnet46LLMNormalizer, DI §15)
            # — an empty cwd would silently run the Claude CLI in the process
            # working dir instead of the document-reader brain bundle.
            raise ValueError(
                "document_reader_project_path is empty — set "
                "DOCUMENT_READER_PROJECT_PATH to the document-reader brain bundle"
            )
        cfg = build_document_reader_config(brain_dir=brain_dir, lab_pool=lab_pool)
        # Register the surface row (idempotent guard) so SURFACES is exercised;
        # MED0 ships exactly this one live row.
        if Surface.DOCUMENT_READER not in SURFACES:
            register_surface(cfg)
        reader = ClaudeProcessManager(
            cwd=cfg.brain_dir,
            brain_dir=cfg.brain_dir,
            common=cfg.common,
            disallowed_tools=cfg.disallowed_tools,
            tools=cfg.tools,
            model=cfg.model,  # opus — vision reads photos / multi-page PDFs
            session_store=None,  # memory-less one-shot (cfg.memory is False)
            pool=cfg.pool,
        )
        return DocumentReaderService(reader)
