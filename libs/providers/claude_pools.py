"""DI for per-pool Claude concurrency + the shared document-reader
(design §2/§3/§4).

The `default` pool IS the module-level DEFAULT_POOL so every direct
ClaudeProcessManager construction shares one cap (behaviour-identical). The lab
pool is a distinct Semaphore(2) handed to the DOCUMENT_READER manager so bulk
reads never starve the manager normalizer. The lab pool is INTERNAL to
DocumentReaderProvider (decision §0.4, option b): Dishka cannot key two values of
the SAME type without extra machinery, so MED0 exposes only DEFAULT_POOL as an
injectable ClaudePool. A later phase that needs the lab pool on its own can add a
thin LabPool(ClaudePool) subclass (its own DI key) — not now (YAGNI).
"""

from __future__ import annotations

import asyncio

from dishka import Provider, Scope, provide

from libs.config import Settings
from libs.models.enums import Surface
from libs.services.claude_pool import (
    DEFAULT_CONCURRENCY,
    DEFAULT_POOL,
    ClaudePool,
    LabOperatorPool,
    LabPool,
)
from libs.services.claude_process_manager import ClaudeProcessManager
from libs.services.document_reader import DocumentReaderService
from libs.services.normalizer_surface import (
    SURFACES,
    build_document_reader_config,
    register_surface,
)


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
        return LabOperatorPool(
            "lab_operator", asyncio.Semaphore(DEFAULT_CONCURRENCY)
        )


class DocumentReaderProvider(Provider):
    scope = Scope.APP

    @provide
    def document_reader_service(
        self, settings: Settings, lab_pool: LabPool
    ) -> DocumentReaderService:
        bundle_dir = settings.document_reader_project_path
        if not bundle_dir:
            # Fail loudly at resolution (cf. ClaudeSonnet46LLMNormalizer, DI §15)
            # — an empty cwd would silently run the Claude CLI in the process
            # working dir instead of the document-reader brain bundle.
            raise ValueError(
                "document_reader_project_path is empty — set "
                "DOCUMENT_READER_PROJECT_PATH to the document-reader brain bundle"
            )
        cfg = build_document_reader_config(bundle_dir=bundle_dir, lab_pool=lab_pool)
        # Register the surface row (idempotent guard) so SURFACES is exercised;
        # MED0 ships exactly this one live row.
        if Surface.DOCUMENT_READER not in SURFACES:
            register_surface(cfg)
        reader = ClaudeProcessManager(
            cwd=cfg.bundle_dir,
            tools=cfg.tools,
            model=cfg.model,  # opus — vision reads photos / multi-page PDFs
            session_store=None,  # memory-less one-shot (cfg.memory is False)
            pool=cfg.pool,
        )
        return DocumentReaderService(reader)
