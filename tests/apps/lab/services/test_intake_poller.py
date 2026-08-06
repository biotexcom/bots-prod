"""Intake queue poller — per-row retry outcomes against real test-DB rows."""

from datetime import timedelta
from unittest.mock import AsyncMock

import asyncpg
import pytest

from apps.lab.config import LabConfig
from apps.lab.repositories.lab_repo import LabRepository, QueueCategory
from apps.lab.services.intake_queue_poller import (
    MAX_ATTEMPTS,
    RETRY_CREDIT_S,
    RETRY_TRANSIENT_S,
    _poll_due,
)
from apps.lab.services.lab_intake_service import RepaintOutcome
from libs.core.timezone import now_tashkent
from tests.apps.lab.conftest import one_room

pytestmark = [
    pytest.mark.asyncio(loop_scope="session"),
]

_REGISTRY = {7: LabConfig(lab_id=7, name="L", rooms=one_room(-100))}


async def _enqueue(
    repo: LabRepository,
    *,
    category: QueueCategory = "transient",
    source_message_id: int | None = None,
) -> tuple[int, int]:
    sid = await repo.create_send(lab_id=7, program="donor", passport_file_id="p")
    qid = await repo.enqueue(
        send_id=sid,
        file_id="f1",
        file_kind="photo",
        thread_id=10,
        category=category,
        source_message_id=source_message_id,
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
    intake.repaint_from_trail.return_value = RepaintOutcome(repainted=True)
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
    intake.repaint_from_trail.return_value = RepaintOutcome(repainted=False)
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
        category="transient",
    )
    intake = AsyncMock()
    intake.repaint_from_trail.return_value = RepaintOutcome(repainted=False)
    intake.intake_file.return_value = True
    await _poll_due(repo, _REGISTRY, intake, now=now_tashkent())
    assert intake.intake_file.call_args.kwargs["mime"] == "application/pdf"


async def test_poller_bumps_on_transient_failure(
    db_pool: asyncpg.Pool, cleanup_lab: None
) -> None:
    repo = LabRepository(db_pool)
    _sid, qid = await _enqueue(repo)
    intake = AsyncMock()
    intake.repaint_from_trail.return_value = RepaintOutcome(repainted=False)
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
    intake.repaint_from_trail.return_value = RepaintOutcome(repainted=False)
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
    intake.repaint_from_trail.return_value = RepaintOutcome(repainted=False)
    intake.intake_file.return_value = False
    await _poll_due(repo, _REGISTRY, intake, now=now_tashkent())
    # dead → never due again, even far in the future
    rows = await repo.claim_due(now=now_tashkent() + timedelta(days=30))
    assert qid not in {r.id for r in rows}


async def test_poller_reclaims_overdue_processing_row(
    db_pool: asyncpg.Pool, cleanup_lab: None
) -> None:
    # §4.11б: a 'processing' row past its crash deadline is a CRASHED in-flight
    # attempt — the poller reclaims and runs it (a live one stays invisible).
    repo = LabRepository(db_pool)
    sid = await repo.create_send(lab_id=7, program="donor", passport_file_id="p")
    qid = await repo.enqueue(
        send_id=sid,
        file_id="f1",
        file_kind="photo",
        thread_id=10,
        category="transient",
        next_attempt_at=now_tashkent() - timedelta(seconds=10),
        status="processing",
    )
    intake = AsyncMock()
    intake.repaint_from_trail.return_value = RepaintOutcome(repainted=False)
    intake.intake_file.return_value = True
    await _poll_due(repo, _REGISTRY, intake, now=now_tashkent())
    intake.intake_file.assert_awaited_once()  # the crashed row was reclaimed
    rows = await repo.claim_due(now=now_tashkent() + timedelta(days=1))
    assert qid not in {r.id for r in rows}  # marked done


async def test_bumped_processing_row_becomes_queued(
    db_pool: asyncpg.Pool, cleanup_lab: None
) -> None:
    # code-review #3: once a crashed 'processing' row is reclaimed and bumped, it
    # must normalize to 'queued' — otherwise every later retry re-logs the poller's
    # `lab_intake_rescued` branch with an ever-growing overdue_s.
    repo = LabRepository(db_pool)
    sid = await repo.create_send(lab_id=7, program="donor", passport_file_id="p")
    qid = await repo.enqueue(
        send_id=sid,
        file_id="f1",
        file_kind="photo",
        thread_id=10,
        category="transient",
        next_attempt_at=now_tashkent() - timedelta(seconds=10),
        status="processing",
    )
    intake = AsyncMock()
    intake.repaint_from_trail.return_value = RepaintOutcome(repainted=False)
    intake.intake_file.return_value = False  # not resolved → poller bumps
    await _poll_due(repo, _REGISTRY, intake, now=now_tashkent())
    (row,) = await repo.claim_due(now=now_tashkent() + timedelta(days=1))
    assert row.id == qid and row.status == "queued"  # normalized, no longer rescued


async def test_poller_dead_letter_posts_resend_line(
    db_pool: asyncpg.Pool, cleanup_lab: None
) -> None:
    # f8c row 24: a dead-lettered file is never silent toward the lab — the «resend»
    # line is POSTED as a fresh reply to the file (via post_notice), not edited.
    repo = LabRepository(db_pool)
    _sid, qid = await _enqueue(repo, source_message_id=333)
    await db_pool.execute(
        "UPDATE call_bot.lab_intake_queue SET attempts=$2 WHERE id=$1",
        qid,
        MAX_ATTEMPTS - 1,
    )
    intake = AsyncMock()
    intake.repaint_from_trail.return_value = RepaintOutcome(repainted=False)
    intake.intake_file.return_value = False
    await _poll_due(repo, _REGISTRY, intake, now=now_tashkent())
    intake.post_notice.assert_awaited_once()
    assert intake.post_notice.await_args.args[0] == -100  # group id
    assert intake.post_notice.await_args.args[1] == 10  # thread id
    assert intake.post_notice.await_args.args[2] == 333  # anchored on the file


async def test_poller_repaint_fc_error_bumps_not_done(
    db_pool: asyncpg.Pool, cleanup_lab: None
) -> None:
    # H1: a repainted row whose completeness re-check still errors is BUMPED (not
    # marked done, not re-read) — bounded by the attempt cap.
    repo = LabRepository(db_pool)
    _sid, qid = await _enqueue(repo)
    intake = AsyncMock()
    intake.repaint_from_trail.return_value = RepaintOutcome(
        repainted=True, completion_error="Claude down"
    )
    now = now_tashkent()
    await _poll_due(repo, _REGISTRY, intake, now=now)
    intake.intake_file.assert_not_awaited()  # never re-reads the file
    # bumped out of the immediate window, due again after the transient interval
    soon = await repo.claim_due(now=now + timedelta(seconds=1))
    assert qid not in {r.id for r in soon}
    later = await repo.claim_due(now=now + timedelta(seconds=RETRY_TRANSIENT_S + 5))
    assert qid in {r.id for r in later}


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


async def test_poller_repaint_fc_error_dead_letters_at_max_attempts(
    db_pool: asyncpg.Pool, cleanup_lab: None
) -> None:
    # Coverage review #5 (mutation-probed): the repaint branch's dead-letter twin —
    # a repainted row whose completeness check still errors AND has exhausted the
    # cap must mark_dead + post the dead-letter notice (never silent).
    repo = LabRepository(db_pool)
    _sid, qid = await _enqueue(repo, source_message_id=333)
    await db_pool.execute(
        "UPDATE call_bot.lab_intake_queue SET attempts=$2 WHERE id=$1",
        qid,
        MAX_ATTEMPTS - 1,
    )
    intake = AsyncMock()
    intake.repaint_from_trail.return_value = RepaintOutcome(
        repainted=True, completion_error="still failing"
    )
    await _poll_due(repo, _REGISTRY, intake, now=now_tashkent())
    intake.post_notice.assert_awaited_once()  # the dead-letter line
    rows = await repo.claim_due(now=now_tashkent() + timedelta(days=30))
    assert qid not in {r.id for r in rows}  # dead — never due again


async def test_poller_raised_failure_bumps_with_backoff(
    db_pool: asyncpg.Pool, cleanup_lab: None
) -> None:
    # Silent-failure review #2: a RAISED per-row failure (not a returned one) must
    # not leave the row due-immediately — it bumps with the category backoff so a
    # crashed repaint cannot re-run a paid turn every poll tick.
    repo = LabRepository(db_pool)
    _sid, qid = await _enqueue(repo)
    intake = AsyncMock()
    intake.repaint_from_trail.side_effect = RuntimeError("mid-repaint crash")
    await _poll_due(repo, _REGISTRY, intake, now=now_tashkent())
    assert qid not in {
        r.id for r in await repo.claim_due(now=now_tashkent())
    }  # NOT due immediately
    (row,) = [
        r
        for r in await repo.claim_due(now=now_tashkent() + timedelta(days=1))
        if r.id == qid
    ]
    assert row.attempts == 1  # the raised attempt is counted toward the cap
