"""DI for per-pool Claude concurrency + the shared document-reader
(design §2/§3/§4).

Four injectable pools, each a distinct Semaphore(2) keyed by its own type so
Dishka can resolve them independently:
- `default` (DEFAULT_POOL) — every direct ClaudeProcessManager shares one cap.
- `lab` (LabPool) — the read_file / document-reader (Sonnet 5 vision) spawn pool, so
  bulk reads never starve the manager normalizer.
- `lab_operator` (LabOperatorPool) — the lab-operator; MUST be a separate
  semaphore from LabPool because the operator calls read_file inside its loop
  (one shared semaphore would deadlock when both operator slots are held).
- `doctor_operator` (DoctorOperatorPool) — the doctor-operator (ф5); a doctor's
  interrogation turn never queues behind lab traffic.
"""

from __future__ import annotations

import asyncio

from dishka import Provider, Scope, provide

from libs.llm.engine.claude_pool import (
    DEFAULT_CONCURRENCY,
    DEFAULT_POOL,
    ClaudePool,
    DoctorOperatorPool,
    LabOperatorPool,
    LabPool,
)


class ClaudePoolProvider(Provider):
    scope = Scope.APP

    @provide
    def default_pool(self) -> ClaudePool:
        # The shared default cap — same object every direct caller already uses.
        return DEFAULT_POOL

    @provide
    def lab_pool(self) -> LabPool:
        # The reader pool (Sonnet 5 read_file spawns). Bulk reads never starve the
        # manager normalizer (separate semaphore).
        return LabPool("lab", asyncio.Semaphore(DEFAULT_CONCURRENCY))

    @provide
    def lab_operator_pool(self) -> LabOperatorPool:
        # The lab-operator pool — distinct from LabPool (read_file nesting).
        return LabOperatorPool("lab_operator", asyncio.Semaphore(DEFAULT_CONCURRENCY))

    @provide
    def doctor_operator_pool(self) -> DoctorOperatorPool:
        # ф5: the doctor-operator pool — a doctor's turn never queues behind the
        # lab's bulk reads (DI §15: one semaphore per surface group).
        return DoctorOperatorPool(
            "doctor_operator", asyncio.Semaphore(DEFAULT_CONCURRENCY)
        )


# NOTE: the old `DocumentReaderProvider` moved to `libs/providers/vision.py` as
# `VisionProvider` (conduit-1a) — DocumentReaderService now delegates to the
# Gemini/Claude VisionReader port instead of a single Opus manager.
