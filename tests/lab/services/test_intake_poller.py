"""Intake queue poller — per-row retry outcomes against real test-DB rows."""

from datetime import timedelta
from unittest.mock import AsyncMock

import asyncpg
import pytest

from lab.repositories.lab_repo import LabRepository
from lab.services.intake_queue_poller import (
    MAX_ATTEMPTS,
    RETRY_TRANSIENT_S,
    _poll_due,
)
from libs.common.timezone import now_tashkent
from libs.lab_registry import LabConfig

pytestmark = [
    pytest.mark.xdist_group("call_bot_db"),
    pytest.mark.asyncio(loop_scope="session"),
]

_REGISTRY = {
    7: LabConfig(
        lab_id=7, name="L", group_id=-100, board_topic_id=2, panel="donor"
    )
}


async def _enqueue(repo: LabRepository) -> tuple[int, int]:
    sid = await repo.create_send(lab_id=7, program="donor", passport_file_id="p")
    qid = await repo.enqueue(
        send_id=sid,
        file_id="f1",
        file_kind="photo",
        thread_id=10,
        reply_message_id=20,
        category="transient",
    )
    return sid, qid


async def test_poller_marks_done_on_success(
    db_pool: asyncpg.Pool, cleanup_lab: None
) -> None:
    repo = LabRepository(db_pool)
    _sid, qid = await _enqueue(repo)
    intake = AsyncMock()
    intake.intake_file.return_value = True
    await _poll_due(repo, _REGISTRY, intake, now=now_tashkent())
    intake.intake_file.assert_awaited_once()
    # 'done' rows are never due again
    rows = await repo.claim_due(now=now_tashkent() + timedelta(days=1))
    assert qid not in {r.id for r in rows}


async def test_poller_bumps_on_transient_failure(
    db_pool: asyncpg.Pool, cleanup_lab: None
) -> None:
    repo = LabRepository(db_pool)
    _sid, qid = await _enqueue(repo)
    intake = AsyncMock()
    intake.intake_file.return_value = False
    now = now_tashkent()
    await _poll_due(repo, _REGISTRY, intake, now=now)
    # bumped out of the immediate window, due again after the transient interval
    assert qid not in {
        r.id for r in await repo.claim_due(now=now + timedelta(seconds=1))
    }
    assert qid in {
        r.id
        for r in await repo.claim_due(now=now + timedelta(seconds=RETRY_TRANSIENT_S + 5))
    }


async def test_poller_marks_dead_after_max_attempts(
    db_pool: asyncpg.Pool, cleanup_lab: None
) -> None:
    repo = LabRepository(db_pool)
    _sid, qid = await _enqueue(repo)
    await db_pool.execute(
        "UPDATE call_bot.lab_intake_queue SET attempts=$2 WHERE id=$1",
        qid,
        MAX_ATTEMPTS - 1,
    )
    intake = AsyncMock()
    intake.intake_file.return_value = False
    await _poll_due(repo, _REGISTRY, intake, now=now_tashkent())
    # dead → never due again, even far in the future
    rows = await repo.claim_due(now=now_tashkent() + timedelta(days=30))
    assert qid not in {r.id for r in rows}
