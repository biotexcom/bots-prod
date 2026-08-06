"""№9 (c/d): N unclear files → N turns, each about ONE file.

Two halves, tested against the substrate each actually runs on:
- the CONDUCTOR half rides the real Redis-backed queue (fakeredis) — the cut has
  to survive a real peek/commit round-trip, not just a list slice;
- the ESCALATION half asserts `_fork_exception` marks its line `own_batch`,
  which is what makes the cut fire at all.

The sibling dedup (§4.6a — ONE mix-up question per PACK) is untouched by this and
is pinned here too, because the two rules pull in opposite directions and a
future reader will want to see that they were weighed together.
"""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Any
from unittest.mock import AsyncMock

import pytest
from fakeredis import FakeServer
from fakeredis.aioredis import FakeRedis

from apps.lab.models.enums import LabProgram
from libs.flows import topic_turns
from libs.flows.topic_turns import (
    BatchInfo,
    TopicKey,
    TopicLine,
    TopicTurnConductor,
    TopicTurnQueue,
    TurnOutcome,
)
from libs.models.enums import Surface
from tests.apps.lab.services.conftest import _stub_eye_escalates

_KEY = TopicKey(chat_id=-100500, thread_id=7)


def _file_line(mid: int, *, own_batch: bool) -> TopicLine:
    return TopicLine(
        message_id=mid,
        from_id=4242,
        text=f"[file f{mid}] анализы [unreadable: blur] снимок",
        surface=Surface.LAB_OPERATOR.value,
        ts="2026-08-06T10:00:00+05:00",
        file_id=f"BQAC{mid}",
        file_kind="document",
        own_batch=own_batch,
    )


@pytest.fixture
def redis() -> FakeRedis:
    return FakeRedis(server=FakeServer(), decode_responses=True)


@pytest.fixture
def fast_windows(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(topic_turns, "QUIET_WINDOW_S", 0.01)
    monkeypatch.setattr(topic_turns, "MAX_BATCH_WAIT_S", 0.05)


async def _wait_for(cond: Callable[[], bool], timeout: float = 5.0) -> None:
    async def _poll() -> None:
        while not cond():
            await asyncio.sleep(0.005)

    await asyncio.wait_for(_poll(), timeout=timeout)


async def test_two_unclear_files_produce_two_separate_turns(
    redis: FakeRedis, fast_windows: None
) -> None:
    """The whole point of №9: before the cut these two lines were folded into
    ONE runner call, so the worker got a single answer about both forms."""
    _ = fast_windows
    calls: list[tuple[TopicLine, ...]] = []

    async def runner(
        key: TopicKey, lines: tuple[TopicLine, ...], info: BatchInfo
    ) -> TurnOutcome:
        calls.append(lines)
        return TurnOutcome.POSTED

    conductor = TopicTurnConductor(TopicTurnQueue(redis))
    conductor.register_runner(Surface.LAB_OPERATOR, runner)
    await conductor.submit(_KEY, _file_line(101, own_batch=True))
    await conductor.submit(_KEY, _file_line(102, own_batch=True))

    try:
        await _wait_for(lambda: len(calls) == 2)
        assert [[ln.message_id for ln in c] for c in calls] == [[101], [102]]
        while await conductor.queue.size(_KEY) != 0:
            await asyncio.sleep(0.005)
    finally:
        await conductor.shutdown()


async def test_operator_chatter_around_a_file_still_batches_up_to_it(
    redis: FakeRedis, fast_windows: None
) -> None:
    """The cut is not a per-line rule: plain lines before the escalated file
    still travel together, so ordinary chatter costs no extra turn."""
    _ = fast_windows
    calls: list[tuple[TopicLine, ...]] = []

    async def runner(
        key: TopicKey, lines: tuple[TopicLine, ...], info: BatchInfo
    ) -> TurnOutcome:
        calls.append(lines)
        return TurnOutcome.POSTED

    plain = TopicLine(
        message_id=1,
        from_id=4242,
        text="сейчас отправлю",
        surface=Surface.LAB_OPERATOR.value,
        ts="2026-08-06T10:00:00+05:00",
    )
    conductor = TopicTurnConductor(TopicTurnQueue(redis))
    conductor.register_runner(Surface.LAB_OPERATOR, runner)
    await conductor.submit(_KEY, plain)
    await conductor.submit(_KEY, _file_line(101, own_batch=True))

    try:
        await _wait_for(lambda: len(calls) == 2)
        assert [[ln.message_id for ln in c] for c in calls] == [[1], [101]]
    finally:
        await conductor.shutdown()


@pytest.mark.asyncio(loop_scope="session")
async def test_the_escalated_file_claims_its_own_batch(
    make_intake_service: Callable[..., Awaitable[Any]],
) -> None:
    """The other half: without `own_batch=True` on the submitted line the cut
    above never fires, and a pack of unreadable forms is back to one answer."""
    svc, _repo, sid = await make_intake_service(LabProgram.DONOR)
    svc._conductor = AsyncMock(spec=TopicTurnConductor)
    _stub_eye_escalates(svc)

    await svc.intake_file(
        send_id=sid,
        file_id="f1",
        file_kind="photo",
        group_id=-100,
        thread_id=7,
        operator_id=5,
    )

    svc._conductor.submit.assert_awaited_once()
    _key, line = svc._conductor.submit.await_args.args
    assert line.own_batch is True
    assert line.file_id == "f1"


def test_the_sibling_dedup_is_a_different_rule_and_still_stands() -> None:
    """§4.6a pulls the OTHER way — ONE mix-up question per PACK — and №9 does not
    touch it: `own_batch` only decides how the lines that ARE submitted get
    batched, never whether one is submitted. Its behaviour is owned by
    `test_lab_intake_service.py::test_a_second_sibling_ambiguous_file_of_the_same_send_joins_silently`;
    this test only pins that the dedup gate still guards the submit, so a future
    reader sees the two rules were weighed together."""
    source = Path("apps/lab/services/lab_intake_service.py").read_text()
    fork = source.split("async def _fork_exception")[1]
    assert "if not deduplicated:" in fork
    assert fork.index("if not deduplicated:") < fork.index("own_batch=True")
