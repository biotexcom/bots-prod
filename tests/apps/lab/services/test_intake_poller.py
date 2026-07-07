"""Intake queue poller — per-row retry outcomes against real test-DB rows."""

from datetime import timedelta
from unittest.mock import AsyncMock

import asyncpg
import pytest

from apps.lab.config import LabConfig
from apps.lab.repositories.lab_repo import LabRepository
from apps.lab.services.intake_queue_poller import (
    MAX_ATTEMPTS,
    RETRY_CREDIT_S,
    RETRY_TRANSIENT_S,
    _poll_due,
)
from libs.core.timezone import now_tashkent

pytestmark = [
    pytest.mark.asyncio(loop_scope="session"),
]

_REGISTRY = {
    7: LabConfig(lab_id=7, name="L", group_id=-100, board_topic_id=2, panel="donor")
}


async def _enqueue(
    repo: LabRepository, *, category: str = "transient"
) -> tuple[int, int]:
    sid = await repo.create_send(lab_id=7, program="donor", passport_file_id="p")
    qid = await repo.enqueue(
        send_id=sid,
        file_id="f1",
        file_kind="photo",
        thread_id=10,
        reply_message_id=20,
        category=category,
    )
    return sid, qid


async def test_poller_repaints_instead_of_rerunning(
    db_pool: asyncpg.Pool, cleanup_lab: None
) -> None:
    # #12C / F-C4: a queued row whose file already has a trail is REPAINTED from
    # the trail — the paid operator NEVER re-runs (no false «🔁 Dublikat»).
    repo = LabRepository(db_pool)
    _sid, qid = await _enqueue(repo)
    intake = AsyncMock()
    intake.repaint_from_trail.return_value = True
    await _poll_due(repo, _REGISTRY, intake, now=now_tashkent())
    intake.intake_file.assert_not_awaited()  # false-Dublikat regression
    rows = await repo.claim_due(now=now_tashkent() + timedelta(days=1))
    assert qid not in {r.id for r in rows}  # mark_done ran


async def test_poller_marks_done_on_success(
    db_pool: asyncpg.Pool, cleanup_lab: None
) -> None:
    repo = LabRepository(db_pool)
    _sid, qid = await _enqueue(repo)
    intake = AsyncMock()
    intake.repaint_from_trail.return_value = False
    intake.intake_file.return_value = True
    await _poll_due(repo, _REGISTRY, intake, now=now_tashkent())
    intake.intake_file.assert_awaited_once()
    # the coarse retry mime is derived from file_kind — photo → image/jpeg.
    assert intake.intake_file.call_args.kwargs["mime"] == "image/jpeg"
    # 'done' rows are never due again
    rows = await repo.claim_due(now=now_tashkent() + timedelta(days=1))
    assert qid not in {r.id for r in rows}


async def test_poller_retry_document_uses_pdf_mime_not_octet_stream(
    db_pool: asyncpg.Pool, cleanup_lab: None
) -> None:
    # Regression: a retried PDF must NOT be re-derived to application/octet-stream
    # (Gemini Part.from_uri cannot read a PDF as octet-stream) — documents map to
    # application/pdf so the retry stays on the native reader.
    repo = LabRepository(db_pool)
    sid = await repo.create_send(lab_id=7, program="donor", passport_file_id="p")
    await repo.enqueue(
        send_id=sid,
        file_id="d1",
        file_kind="document",
        thread_id=10,
        reply_message_id=20,
        category="transient",
    )
    intake = AsyncMock()
    intake.repaint_from_trail.return_value = False
    intake.intake_file.return_value = True
    await _poll_due(repo, _REGISTRY, intake, now=now_tashkent())
    assert intake.intake_file.call_args.kwargs["mime"] == "application/pdf"


async def test_poller_bumps_on_transient_failure(
    db_pool: asyncpg.Pool, cleanup_lab: None
) -> None:
    repo = LabRepository(db_pool)
    _sid, qid = await _enqueue(repo)
    intake = AsyncMock()
    intake.repaint_from_trail.return_value = False
    intake.intake_file.return_value = False
    now = now_tashkent()
    await _poll_due(repo, _REGISTRY, intake, now=now)
    # bumped out of the immediate window, due again after the transient interval
    assert qid not in {
        r.id for r in await repo.claim_due(now=now + timedelta(seconds=1))
    }
    assert qid in {
        r.id
        for r in await repo.claim_due(
            now=now + timedelta(seconds=RETRY_TRANSIENT_S + 5)
        )
    }


async def test_poller_bumps_credit_limit_by_the_long_interval(
    db_pool: asyncpg.Pool, cleanup_lab: None
) -> None:
    repo = LabRepository(db_pool)
    _sid, qid = await _enqueue(repo, category="credit_limit")
    intake = AsyncMock()
    intake.repaint_from_trail.return_value = False
    intake.intake_file.return_value = False
    now = now_tashkent()
    await _poll_due(repo, _REGISTRY, intake, now=now)
    # NOT due again after the short transient window — credit pool waits ~1h
    assert qid not in {
        r.id
        for r in await repo.claim_due(
            now=now + timedelta(seconds=RETRY_TRANSIENT_S + 5)
        )
    }
    # due once the long credit interval elapses
    assert qid in {
        r.id
        for r in await repo.claim_due(now=now + timedelta(seconds=RETRY_CREDIT_S + 5))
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
    intake.repaint_from_trail.return_value = False
    intake.intake_file.return_value = False
    await _poll_due(repo, _REGISTRY, intake, now=now_tashkent())
    # dead → never due again, even far in the future
    rows = await repo.claim_due(now=now_tashkent() + timedelta(days=30))
    assert qid not in {r.id for r in rows}


async def test_poller_orphan_row_marked_dead_without_running_intake(
    db_pool: asyncpg.Pool, cleanup_lab: None
) -> None:
    # The lab disappeared from the registry (or the send was deleted): the row is
    # dead-lettered immediately, bypassing the attempt cap, and intake is NOT run.
    repo = LabRepository(db_pool)
    _sid, qid = await _enqueue(repo)
    intake = AsyncMock()
    await _poll_due(repo, {}, intake, now=now_tashkent())  # empty registry → cfg None
    intake.intake_file.assert_not_awaited()
    rows = await repo.claim_due(now=now_tashkent() + timedelta(days=30))
    assert qid not in {r.id for r in rows}
