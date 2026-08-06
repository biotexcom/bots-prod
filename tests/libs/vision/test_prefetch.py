"""The capture-time speculative read (vision-speed §4.6). Process-local by
design: a restart miss degrades to today's live read, byte for byte."""

from __future__ import annotations

import asyncio
from unittest.mock import AsyncMock

import pytest
import structlog.testing

from libs.llm.engine.document_reader import DocumentFacts, DocumentReaderService
from libs.models.enums import Surface
from libs.vision.prefetch import (
    _MAX_ENTRIES,
    LAB_PREFETCH_CONCURRENCY,
    VisionPrefetchService,
)
from libs.vision.prompt import LAB_PERCEPTION_PROMPT


def _facts() -> DocumentFacts:
    return DocumentFacts(doc_type="analysis_form", parse_ok=True)


def _service(facts: DocumentFacts | None = None) -> AsyncMock:
    reader = AsyncMock(spec=DocumentReaderService)
    reader.read.return_value = facts or DocumentFacts(
        doc_type="passport", parse_ok=True
    )
    return reader


async def test_a_claim_returns_the_prefetched_facts_without_a_second_read() -> None:
    reader = _service()
    svc = VisionPrefetchService(reader)
    svc.start(file_id="f1", mime="image/jpeg", telegram_id=7, contact_id=1)
    facts = await svc.claim("f1")
    assert facts is not None and facts.doc_type == "passport"
    reader.read.assert_awaited_once()
    assert reader.read.await_args.kwargs["surface"] is Surface.MANAGER_ANALYSES


async def test_start_is_idempotent_per_file() -> None:
    reader = _service()
    svc = VisionPrefetchService(reader)
    svc.start(file_id="f1", mime="image/jpeg", telegram_id=7, contact_id=1)
    svc.start(file_id="f1", mime="image/jpeg", telegram_id=7, contact_id=1)
    await svc.claim("f1")
    reader.read.assert_awaited_once()


async def test_an_unknown_file_claims_nothing() -> None:
    assert await VisionPrefetchService(_service()).claim("never-started") is None


async def test_a_second_claim_of_the_same_file_reuses_the_finished_read() -> None:
    # One dialog can read the same photo twice (the MRZ re-read path); the
    # entry is KEPT after a claim so the second one costs nothing.
    reader = _service()
    svc = VisionPrefetchService(reader)
    svc.start(file_id="f1", mime="image/jpeg", telegram_id=7, contact_id=1)
    assert await svc.claim("f1") is not None
    assert await svc.claim("f1") is not None
    reader.read.assert_awaited_once()


async def test_a_crashed_prefetch_pages_and_claims_none() -> None:
    reader = AsyncMock(spec=DocumentReaderService)
    reader.read.side_effect = RuntimeError("vertex down")
    svc = VisionPrefetchService(reader)
    with structlog.testing.capture_logs() as logs:
        svc.start(file_id="f1", mime="image/jpeg", telegram_id=7, contact_id=1)
        assert await svc.claim("f1") is None
        await svc.drain()
    assert any(log["event"] == "vision_prefetch_crashed" for log in logs)


async def test_a_cancelled_claimer_does_not_kill_the_shared_read() -> None:
    started = asyncio.Event()
    release = asyncio.Event()

    async def _slow(**_: object) -> DocumentFacts:
        started.set()
        await release.wait()
        return DocumentFacts(doc_type="passport", parse_ok=True)

    reader = AsyncMock(spec=DocumentReaderService)
    reader.read.side_effect = _slow
    svc = VisionPrefetchService(reader)
    svc.start(file_id="f1", mime="image/jpeg", telegram_id=7, contact_id=1)
    await started.wait()
    first = asyncio.create_task(svc.claim("f1"))
    await asyncio.sleep(0)
    first.cancel()
    with pytest.raises(asyncio.CancelledError):
        await first
    release.set()
    assert (await svc.claim("f1")) is not None  # the read survived the cancel


async def test_the_video_prompt_is_chosen_by_mime() -> None:
    from libs.vision.prompt import PERCEPTION_PROMPT_VIDEO

    reader = _service()
    svc = VisionPrefetchService(reader)
    svc.start(file_id="v1", mime="video/mp4", telegram_id=7, contact_id=1)
    await svc.claim("v1")
    assert reader.read.await_args.kwargs["prompt"] is PERCEPTION_PROMPT_VIDEO


async def test_the_done_overflow_is_trimmed_back_to_the_cap() -> None:
    # 300 finished-but-unclaimed reads must not sit in the registry forever —
    # the next start() trims the oldest DONE entries down to the cap
    # (Post-work mutation probe: neutering the trim slice went unpunished).
    reader = AsyncMock(spec=DocumentReaderService)
    reader.read.return_value = DocumentFacts(doc_type="passport", parse_ok=True)
    svc = VisionPrefetchService(reader)
    for i in range(300):
        svc.start(file_id=f"f{i}", mime="image/jpeg", telegram_id=7, contact_id=1)
    await svc.drain()  # all 300 are DONE now
    svc.start(file_id="fresh", mime="image/jpeg", telegram_id=7, contact_id=1)
    assert len(svc._entries) <= _MAX_ENTRIES + 1  # cap survivors + the fresh one
    await svc.drain()


async def test_a_running_read_older_than_the_ttl_survives_eviction() -> None:
    # The TTL sweep is for FINISHED entries a dialog never claimed. A read
    # still in flight — however old — must survive it (Post-work mutation
    # probe: dropping `task.done()` from the TTL branch went unpunished).
    release = asyncio.Event()

    async def _slow(**_: object) -> DocumentFacts:
        await release.wait()
        return DocumentFacts(doc_type="passport", parse_ok=True)

    reader = AsyncMock(spec=DocumentReaderService)
    reader.read.side_effect = _slow
    svc = VisionPrefetchService(reader)
    svc.start(file_id="old-slow", mime="image/jpeg", telegram_id=7, contact_id=1)
    svc._entries["old-slow"].started_at -= 10_000  # far past _PREFETCH_TTL_S
    svc.start(file_id="fresh", mime="image/jpeg", telegram_id=7, contact_id=1)
    release.set()
    assert (await svc.claim("old-slow")) is not None
    await svc.drain()


async def test_eviction_never_cancels_a_read_still_in_flight() -> None:
    # The registry is capped; a RUNNING task must survive the sweep, or a
    # manager's own photo read would be killed by someone else's traffic.
    release = asyncio.Event()

    async def _slow(**_: object) -> DocumentFacts:
        await release.wait()
        return DocumentFacts(doc_type="passport", parse_ok=True)

    reader = AsyncMock(spec=DocumentReaderService)
    reader.read.side_effect = _slow
    svc = VisionPrefetchService(reader)
    for i in range(300):  # well past _MAX_ENTRIES
        svc.start(file_id=f"f{i}", mime="image/jpeg", telegram_id=7, contact_id=1)
    release.set()
    assert (await svc.claim("f0")) is not None
    await svc.drain()


async def test_the_lab_arm_reads_its_own_contract_and_is_attributed_to_it() -> None:
    """lab-one §4.11: the lab's prefetch runs the LAB perception contract and
    its llm_usage row is attributed to Surface.LAB_OPERATOR."""
    reader = AsyncMock()
    reader.read.return_value = _facts()
    svc = VisionPrefetchService(reader)

    svc.start(
        file_id="f-lab",
        mime="image/jpeg",
        telegram_id=1,
        contact_id=2,
        surface=Surface.LAB_OPERATOR,
    )
    await svc.drain()

    kwargs = reader.read.await_args.kwargs
    assert kwargs["surface"] is Surface.LAB_OPERATOR
    assert kwargs["prompt"] is LAB_PERCEPTION_PROMPT


async def test_the_manager_arm_is_unchanged_by_default() -> None:
    reader = AsyncMock()
    reader.read.return_value = _facts()
    svc = VisionPrefetchService(reader)

    svc.start(file_id="f-mgr", mime="image/jpeg", telegram_id=1, contact_id=2)
    await svc.drain()

    kwargs = reader.read.await_args.kwargs
    assert kwargs["surface"] is Surface.MANAGER_ANALYSES
    assert kwargs["prompt"] is not LAB_PERCEPTION_PROMPT


async def test_the_lab_pack_never_exceeds_its_in_flight_cap() -> None:
    """§4.20a: a 30-file drop must not put 30 reads in flight. The cap bounds
    queued task objects; the inner GEMINI_VISION_SEMAPHORE (2) still bounds the
    HTTP calls and is deliberately NOT widened (C7)."""
    live = 0
    peak = 0

    async def _read(**_kwargs: object) -> DocumentFacts:
        nonlocal live, peak
        live += 1
        peak = max(peak, live)
        await asyncio.sleep(0)
        live -= 1
        return _facts()

    reader = AsyncMock()
    reader.read.side_effect = _read
    svc = VisionPrefetchService(reader)

    for i in range(30):
        svc.start(
            file_id=f"pack-{i}",
            mime="image/jpeg",
            telegram_id=1,
            contact_id=2,
            surface=Surface.LAB_OPERATOR,
        )
    await svc.drain()

    assert peak <= LAB_PREFETCH_CONCURRENCY
    assert reader.read.await_count == 30


async def test_the_lab_prefetch_read_carries_the_full_response_schema() -> None:
    """queue §8 (2026-08-05): the schema is back on the lab read, and this time
    it DECLARES every field the code consumes. The 2026-08-04 break was not
    «schemas are wrong» — it was a schema declaring `doc_type` alone, which,
    because a Gemini response schema is EXHAUSTIVE, truncated every reading to
    the type and escalated every file as «unknown_whose». So the assertion here
    is not «a schema was passed» (the claim that shipped WITH the break, about
    our call and not about the answer) but «the schema it passed declares the
    patient name and the analyses»."""
    lab_reader = _service()
    lab = VisionPrefetchService(lab_reader)
    lab.start(
        file_id="f1",
        mime="image/jpeg",
        telegram_id=7,
        contact_id=1,
        surface=Surface.LAB_OPERATOR,
    )
    await lab.claim("f1")
    schema = lab_reader.read.await_args.kwargs.get("response_schema")
    assert schema is not None
    assert {"patient_name", "patient_date_of_birth", "analyses"} <= set(
        schema.properties or {}
    )

    manager_reader = _service()
    manager = VisionPrefetchService(manager_reader)
    manager.start(file_id="f2", mime="image/jpeg", telegram_id=7, contact_id=1)
    await manager.claim("f2")
    # The MANAGER arm stays UNCONSTRAINED, and this assertion is the guard
    # against the obvious "make it symmetric" refactor: `perception_schema_for`
    # returns a doc_type-ONLY shape for every non-lab surface, so passing it here
    # would blank surname / dob / passport_no on every passport read — the same
    # break, one surface across.
    assert manager_reader.read.await_args.kwargs.get("response_schema") is None
