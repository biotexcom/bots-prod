"""Live-acceptance regressions (design §1 success criteria).

F-C7 (16:33): broken PDF + TelegramRetryAfter 34s at the FIRST group send →
file lost with zero trace. Now: capture + journal happen BEFORE any group I/O,
and the 429 is absorbed by the sender.

F-C4 (15:19): recorded file + RetryAfter at the verdict edit → parked →
re-run → false «🔁 Dublikat». Now: one paid operator run, ever.
"""

from datetime import timedelta
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import asyncpg
import pytest
from aiogram.exceptions import TelegramRetryAfter

from apps.lab.config import LabConfig
from apps.lab.models.enums import LabProgram
from apps.lab.services.intake_queue_poller import _poll_due
from libs.core.timezone import now_tashkent
from tests.apps.lab.conftest import one_room
from tests.apps.lab.services.conftest import (
    _stub_eye_not_in_panel,
    _stub_operator_records_trail,
)

pytestmark = [
    pytest.mark.asyncio(loop_scope="session"),
]


async def test_fc7_flood_at_the_notice_post_loses_nothing(
    make_intake_service: Any,
) -> None:
    # F-C7's guarantee, on the SURVIVING post path (owner 2026-08-09: refusal
    # replies fork to the brain and post nothing — the template posts left are
    # the poller notices). The sender RE-CALLS bot.send_message on a 429
    # (group_sender.py:438); a flood-once function models the live shape.
    from apps.lab.features.board.templates import BoardTemplates

    svc, _repo, send_id = await make_intake_service(LabProgram.DONOR)
    calls = {"n": 0}

    def flood_once(**_kw: object) -> MagicMock:
        calls["n"] += 1
        if calls["n"] == 1:
            raise TelegramRetryAfter(
                method=None,  # type: ignore[arg-type]
                message="flood",
                retry_after=34,
            )
        return MagicMock(message_id=5)

    svc._bot.send_message.side_effect = flood_once
    mid = await svc._post_outcome_reply(
        -100,
        9,
        BoardTemplates.dead_letter_line,
        source_message_id=None,
        send_id=send_id,
    )
    assert mid == 5  # the 429 was absorbed + retried, never raised
    assert calls["n"] >= 2


async def test_a_refusal_during_intake_posts_nothing_and_closes_the_row(
    make_intake_service: Any,
) -> None:
    # The other half of the old F-C7 scenario: a refused file's intake ends
    # with the journal row closed and ZERO template posts (the brain speaks).
    svc, repo, send_id = await make_intake_service(LabProgram.DONOR)
    svc._conductor = AsyncMock()
    _stub_eye_not_in_panel(svc)
    resolved = await svc.intake_file(
        send_id=send_id,
        file_id="f1",
        file_kind="document",
        group_id=-100,
        thread_id=9,
        operator_id=1,
        mime="application/pdf",
    )
    assert resolved is True
    svc._capture.capture_and_classify.assert_awaited_once()
    svc._bot.send_message.assert_not_awaited()
    svc._conductor.submit.assert_awaited_once()
    rows = await repo.claim_due(now=now_tashkent() + timedelta(days=1))
    assert not [r for r in rows if r.file_id == "f1"]


async def test_fc4_cascade_runs_vision_exactly_once(
    make_intake_service: Any,
    db_pool: asyncpg.Pool,
    cleanup_lab: None,
) -> None:
    # intake records the trail; a queued row for the same file is left behind
    # (simulated crash before mark_done) — the poller must REPAINT from the
    # trail, never re-run the paid operator.
    svc, repo, send_id = await make_intake_service(LabProgram.DONOR)
    _stub_operator_records_trail(svc, repo, send_id, file_id="f1")
    qid = await repo.enqueue(
        send_id=send_id,
        file_id="f1",
        file_kind="photo",
        thread_id=9,
        category="transient",
    )
    registry = {1: LabConfig(lab_id=1, name="L", rooms=one_room(-100))}
    # write the trail through one real intake run
    await svc.intake_file(
        send_id=send_id,
        file_id="f1",
        file_kind="photo",
        group_id=-100,
        thread_id=9,
        operator_id=1,
    )
    reads_before = svc._prefetcher.claim.await_count
    await _poll_due(repo, registry, svc, now=now_tashkent())
    assert svc._prefetcher.claim.await_count == reads_before  # NO re-read
    rows = await repo.claim_due(now=now_tashkent() + timedelta(days=1))
    assert qid not in {r.id for r in rows}  # repainted + done
