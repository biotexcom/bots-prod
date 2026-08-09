"""VisionPrefetchService — the eye starts reading when the file LANDS, not when
the brain asks (vision-speed §4.6).

The manager's photo turn used to pay the whole read inside the model turn: the
brain called `read_file`, and only then did the eye start. Here CODE fires the
read the moment the file is captured, in parallel with the brain's first
thought; `read_file` then awaits a task that is usually already finished.

Process-local BY DESIGN (`architecture.md`'s lossy-cache class): a restart, an
eviction or a miss degrades to exactly today's live read — never a wrong answer,
only a slower one. Nothing here is persisted, so no PII leaves the process.
"""

from __future__ import annotations

import asyncio
import time
from contextlib import AsyncExitStack
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

import structlog

from libs.models.enums import Surface
from libs.vision.prompt import perception_prompt_for, perception_schema_for

if TYPE_CHECKING:
    from libs.llm.engine.document_reader import DocumentFacts, DocumentReaderService

logger = structlog.get_logger(__name__)

# A dialog that has not claimed its read within 15 minutes is over.
_PREFETCH_TTL_S: Final[float] = 900.0
# A hard ceiling on the registry: an unclaimed entry is ~one DocumentFacts.
_MAX_ENTRIES: Final[int] = 256
# lab-one §4.20a: the LAB drops whole packs at once (a girl hands over 30 files
# in one burst), so its arm bounds how many reads are in flight. Deliberately
# NOT the same knob as `GEMINI_VISION_SEMAPHORE` (2), which bounds concurrent
# HTTP calls for the manager/doctor surfaces and the classifier (Clarify C7).
# This cap bounds queued task objects; the HTTP width for lab reads is
# `LAB_GEMINI_VISION_SEMAPHORE` (10, owner 2026-08-09) — the two caps match, so
# a 30-file pack drains 10-wide end to end.
LAB_PREFETCH_CONCURRENCY: Final[int] = 10
_LAB_READ_SEMAPHORE: Final[asyncio.Semaphore] = asyncio.Semaphore(
    LAB_PREFETCH_CONCURRENCY
)


@dataclass(slots=True)
class _Entry:
    task: asyncio.Task[DocumentFacts]
    started_at: float


class VisionPrefetchService:
    """One APP-scope registry of in-flight/finished reads, keyed by file_id."""

    __slots__ = ("_entries", "_reader")

    def __init__(self, reader: DocumentReaderService) -> None:
        self._reader = reader
        self._entries: dict[str, _Entry] = {}

    def start(
        self,
        *,
        file_id: str,
        mime: str,
        telegram_id: int,
        contact_id: int | None,
        surface: Surface = Surface.MANAGER_ANALYSES,
    ) -> None:
        """Fire the read for a freshly captured file. Idempotent per file_id:
        a second call while the first is live (or done) is a no-op.

        `surface` picks the reading CONTRACT and attributes the `llm_usage` row
        (lab-one §4.11) — the manager default keeps every shipped call site
        unchanged."""
        self._evict()
        if file_id in self._entries:
            return
        task = asyncio.create_task(
            self._read(
                file_id=file_id,
                mime=mime,
                telegram_id=telegram_id,
                contact_id=contact_id,
                surface=surface,
            ),
            name=f"vision-prefetch-{file_id}",
        )
        # The registry IS the strong reference (asyncio has always held its
        # task set weakly — a bare create_task can be GC'd mid-flight); an
        # entry is dropped only by eviction or by a cancelled task.
        self._entries[file_id] = _Entry(task=task, started_at=time.monotonic())
        task.add_done_callback(lambda t: self._on_done(file_id, t))

    async def claim(self, file_id: str) -> DocumentFacts | None:
        """The prefetched facts, or None when there is nothing to claim (the
        caller then reads live). A CANCELLED claimer must not kill the shared
        read — the brain turn can be cancelled at any moment."""
        entry = self._entries.get(file_id)
        if entry is None:
            logger.info("vision_prefetch_claim_miss", file_id=file_id)
            return None
        try:
            facts = await asyncio.shield(entry.task)
        except Exception:
            # Deliberately broad, and NOT the `error-handling.md` §5
            # anti-pattern: nothing is hidden. `_on_done` was attached at
            # `start()`, so it runs BEFORE this awaiter resumes and has already
            # logged the failure at ERROR with its traceback
            # (`vision_prefetch_crashed`). Narrowing here would only let an
            # unanticipated error escape into the brain's turn, where today it
            # degrades to a live read. CancelledError is a BaseException and
            # deliberately propagates — a cancelled SHARED read is not a miss.
            logger.info("vision_prefetch_claim_miss", file_id=file_id, crashed=True)
            return None
        logger.info(
            "vision_prefetch_claim_hit", file_id=file_id, doc_type=facts.doc_type
        )
        return facts

    async def drain(self) -> None:
        """Await every live prefetch — the tests' and shutdown's flush."""
        tasks = [e.task for e in self._entries.values() if not e.task.done()]
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)

    async def _read(
        self,
        *,
        file_id: str,
        mime: str,
        telegram_id: int,
        contact_id: int | None,
        surface: Surface,
    ) -> DocumentFacts:
        started = time.monotonic()
        logger.info(
            "vision_prefetch_started",
            file_id=file_id,
            mime=mime,
            contact_id=contact_id,
            surface=surface.value,
        )
        # The lab arm holds the pack belt around its read; the manager arm does
        # not, because its reads are one-at-a-time by construction.
        async with AsyncExitStack() as stack:
            if surface is Surface.LAB_OPERATOR:
                await stack.enter_async_context(_LAB_READ_SEMAPHORE)
            facts = await self._reader.read(
                telegram_id=telegram_id,
                prompt=perception_prompt_for(mime, surface=surface),
                file_id=file_id,
                surface=surface,
                # LAB ONLY, and the asymmetry is load-bearing. A Gemini response
                # schema is EXHAUSTIVE: the eye may return NOTHING it does not
                # declare. The lab schema declares every field the lab code
                # consumes (queue §8, guarded by
                # tests/libs/vision/test_perception_contract.py), so
                # constraining that read costs nothing and buys a contract.
                # Every OTHER surface still gets the doc_type-ONLY shape, and
                # handing THAT to the manager's passport read would blank
                # surname / dob / passport_no — the 2026-08-04 lab break
                # (fe9a3c383 → reverted 2f5398eae) moved one surface across.
                response_schema=(
                    perception_schema_for(mime, surface=surface)
                    if surface is Surface.LAB_OPERATOR
                    else None
                ),
            )
        logger.info(
            "vision_prefetch_completed",
            file_id=file_id,
            doc_type=facts.doc_type,
            parse_ok=facts.parse_ok,
            elapsed_ms=int((time.monotonic() - started) * 1000),
        )
        return facts

    def _on_done(self, file_id: str, task: asyncio.Task[DocumentFacts]) -> None:
        if task.cancelled():
            self._entries.pop(file_id, None)
            return
        if (exc := task.exception()) is not None:
            # A speculative read that dies is invisible to the manager (the
            # tool falls back to a live read) — it must page, or the whole
            # prefetch could rot silently.
            logger.error("vision_prefetch_crashed", file_id=file_id, exc_info=exc)

    def _evict(self) -> None:
        """Drop finished entries older than the TTL, then the oldest DONE ones
        until the registry fits. A RUNNING task is never evicted."""
        now = time.monotonic()
        for fid, entry in list(self._entries.items()):
            if entry.task.done() and now - entry.started_at > _PREFETCH_TTL_S:
                del self._entries[fid]
        if len(self._entries) <= _MAX_ENTRIES:
            return
        done = sorted(
            ((fid, e) for fid, e in self._entries.items() if e.task.done()),
            key=lambda pair: pair[1].started_at,
        )
        for fid, _entry in done[: len(self._entries) - _MAX_ENTRIES]:
            del self._entries[fid]
