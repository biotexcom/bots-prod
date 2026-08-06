"""Intake retry poller (design §4) — the no-picker safety net.

When Claude is down the file is parked in `lab_intake_queue`; this APScheduler job
(mirror of the LAB1 topic sweep) claims due rows and re-runs the operator. Two
retry intervals by error category — transient (~60 s) vs the $200/mo credit pool
(~1 h, won't recover for a while). A row that exhausts the attempt cap is marked
dead with a one-time error-topic line (never silent). Single uvicorn worker +
APScheduler `max_instances=1` → only one poller runs, so `claim_due`'s
`FOR UPDATE SKIP LOCKED` is belt-and-suspenders, not load-bearing.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import TYPE_CHECKING

import asyncpg
import structlog

from apps.lab.features.board.render import OPERATOR_ROOM_LANGUAGE, force_lang
from apps.lab.features.board.templates import BoardTemplates
from apps.lab.services.send_locks import send_lock
from libs.core.timezone import now_tashkent

if TYPE_CHECKING:
    from fastapi import FastAPI

    from apps.lab.config import LabConfig
    from apps.lab.repositories.lab_repo import (
        LabRepository,
        QueueCategory,
        QueueRow,
    )
    from apps.lab.services.lab_intake_service import LabIntakeService, RepaintOutcome
    from libs.models.enums import FileKind

logger = structlog.get_logger(__name__)

RETRY_TRANSIENT_S = 60  # server overloaded / timeout / rate limit — recovers fast
RETRY_CREDIT_S = 3600  # the $200/mo Agent-SDK pool — won't recover for a while
MAX_ATTEMPTS = 5


def retry_seconds(category: QueueCategory) -> int:
    """The single source of truth for the re-due interval per retry category —
    shared by the poller's bump and the first-attempt park in the intake service."""
    return RETRY_CREDIT_S if category == "credit_limit" else RETRY_TRANSIENT_S


POLL_BATCH = 5
# The lab worker who dropped the file is not stored on the queue row; a retry is a
# system action, attributed to this sentinel.
_SYSTEM_OPERATOR = 0
# The queue row does not persist a mime (owner decision, 1a); on a retry re-derive
# it coarsely from file_kind. `document` → `application/pdf` (NOT octet-stream):
# lab documents are overwhelmingly PDFs, and Gemini `Part.from_uri` cannot read a
# PDF sent as octet-stream — octet-stream would force every retried PDF off the
# native reader onto the costlier Claude fallback.
# PUBLIC since lab-dob-cross-check: the disarmed re-submit
# (`intake_batch.resubmit_disarmed`) is a SECOND consumer and imports it rather
# than copying the reasoning above.
MIME_BY_KIND: dict[FileKind, str] = {
    "video": "video/mp4",
    "photo": "image/jpeg",
    "document": "application/pdf",
}


async def _poll_due(
    repo: LabRepository,
    registry: dict[int, LabConfig],
    intake: LabIntakeService,
    *,
    now: datetime,
) -> None:
    # Dead-letter lines are operator-facing (T28: named, not a bare literal).
    force_lang(OPERATOR_ROOM_LANGUAGE)
    rows = await repo.claim_due(now=now, limit=POLL_BATCH)
    for row in rows:
        try:
            await _poll_one_row(repo, registry, intake, row, now=now)
        except Exception:
            # Per-row isolation: one row's failure never aborts the batch. A
            # RAISED failure must also not leave the row due-immediately (a
            # tight every-tick loop, potentially re-running a paid turn each
            # minute) — apply the same bump/dead-letter discipline as a
            # returned failure (silent-failure review #2).
            logger.exception("lab_intake_retry_failed", queue_id=row.id)
            try:
                if row.attempts + 1 >= MAX_ATTEMPTS:
                    await repo.mark_dead(row.id)
                    logger.error(
                        "lab_intake_retry_dead",
                        queue_id=row.id,
                        file_id=row.file_id,
                        attempts=row.attempts + 1,
                    )
                else:
                    await repo.bump_attempt(
                        row.id, now + timedelta(seconds=retry_seconds(row.category))
                    )
            except (asyncpg.PostgresError, asyncpg.InterfaceError):
                # DB down (likely the primary fault) — the row keeps its old
                # deadline; the next pass retries. Never silent.
                logger.exception("lab_intake_retry_bump_failed", queue_id=row.id)


async def _poll_one_row(
    repo: LabRepository,
    registry: dict[int, LabConfig],
    intake: LabIntakeService,
    row: QueueRow,
    *,
    now: datetime,
) -> None:
    """One claimed queue row: rescue-log, resolve its lab config (dead-letter an
    orphan), then either repaint from an existing trail (#12C / F-C4) or run a
    full retry — never both, and never re-run the paid operator on a file that
    already has a trail."""
    if row.status == "processing":
        # fix-2 §4.11б: a 'processing' row past its deadline is a CRASHED
        # in-flight attempt (a live one is invisible until the deadline),
        # distinct from a normal parked 'queued' retry.
        logger.info(
            "lab_intake_rescued",
            queue_id=row.id,
            overdue_s=int((now - row.next_attempt_at).total_seconds()),
        )
    send = await repo.get(row.send_id)
    cfg = registry.get(send.lab_id) if send is not None else None
    if send is None or cfg is None:
        await repo.mark_dead(row.id)
        # ERROR (not warning): a permanently-dropped orphaned file must reach the
        # error topic — there is no lab group to post a courtesy line to.
        logger.error("lab_intake_retry_orphan", queue_id=row.id, file_id=row.file_id)
        return
    # #12C / F-C4: if the file already has a trail (a crash/flood struck AFTER
    # the paid operator recorded), REPAINT from the trail — never re-run the
    # operator (which would double-read and false-«Dublikat»).
    outcome = await intake.repaint_from_trail(
        send_id=row.send_id,
        file_id=row.file_id,
        file_kind=row.file_kind,
        group_id=cfg.primary_room.group_id,
        thread_id=row.thread_id,
        reply_id=row.reply_message_id,
        operator_id=_SYSTEM_OPERATOR,
    )
    if outcome.repainted:
        await _finish_repaint(repo, intake, cfg, row, outcome, now=now)
        return
    await _finish_retry(repo, intake, cfg, row, now=now)


async def _close_retry(
    repo: LabRepository,
    intake: LabIntakeService,
    cfg: LabConfig,
    row: QueueRow,
    *,
    resolved: bool,
    now: datetime,
    done_outcome: str,
    fail_outcome: str,
) -> None:
    """The shared done / dead-letter / bump tail of a poller pass (f9 row 17 —
    a mechanical in-file dedup): resolved → `mark_done` + INFO(done_outcome);
    attempts cap → `mark_dead` + ERROR + the dead-letter notice (never silent
    toward the lab worker, f8c row 24); else `bump_attempt` + INFO(fail_outcome).

    The callers keep their OWN preludes and their own `outcome` values — those
    are stable analytics keys (logging.md §8)."""
    if resolved:
        await repo.mark_done(row.id)
        logger.info("lab_intake_retry", queue_id=row.id, outcome=done_outcome)
        return
    if row.attempts + 1 >= MAX_ATTEMPTS:
        await repo.mark_dead(row.id)
        # never silent: ERROR reaches the error topic via TelegramErrorHandler
        logger.error(
            "lab_intake_retry_dead",
            queue_id=row.id,
            file_id=row.file_id,
            attempts=row.attempts + 1,
        )
        await intake.post_notice(
            cfg.primary_room.group_id,
            row.thread_id,
            row.source_message_id,
            # T38: a CALLABLE — the notice is re-rendered under each room's own
            # language rather than translated (the template already holds both).
            BoardTemplates.dead_letter_line,
            send_id=row.send_id,
        )
        return
    seconds = retry_seconds(row.category)
    await repo.bump_attempt(row.id, now + timedelta(seconds=seconds))
    logger.info(
        "lab_intake_retry",
        queue_id=row.id,
        outcome=fail_outcome,
        attempts=row.attempts + 1,
    )


async def _finish_repaint(
    repo: LabRepository,
    intake: LabIntakeService,
    cfg: LabConfig,
    row: QueueRow,
    outcome: RepaintOutcome,
    *,
    now: datetime,
) -> None:
    """The repainted-from-trail branch: persist a freshly-posted outcome id
    (f8c clarify 3), then done / dead-letter / bump exactly as a full retry
    would, but scoped to the completeness check only (H1) — the file itself is
    never re-read."""
    if outcome.posted_message_id is not None:
        await repo.set_queue_reply(row.id, outcome.posted_message_id)
    # H1 on the bump arm: the completeness check still fails — the shared tail
    # bumps so the poller re-attempts it (never re-reads the file; capped).
    await _close_retry(
        repo,
        intake,
        cfg,
        row,
        resolved=not outcome.completion_error,
        now=now,
        done_outcome="repainted",
        fail_outcome="completion_failed",
    )


async def _finish_retry(
    repo: LabRepository,
    intake: LabIntakeService,
    cfg: LabConfig,
    row: QueueRow,
    *,
    now: datetime,
) -> None:
    """No existing trail — run the full `intake_file` retry, then done / dead-
    letter / bump per its result."""
    # Under the shared per-send lock (Post-work reviewer finding): the
    # once-per-pack mix-up dedup is a read-then-write over the FSM stash, so
    # an unlocked retry interleaving with a live burst flush of the same send
    # could ask the question twice or drop a freshly-stashed entry.
    async with send_lock(row.send_id):
        resolved = await intake.intake_file(
            send_id=row.send_id,
            file_id=row.file_id,
            file_kind=row.file_kind,
            mime=MIME_BY_KIND.get(row.file_kind, "application/octet-stream"),
            group_id=cfg.primary_room.group_id,
            thread_id=row.thread_id,
            operator_id=_SYSTEM_OPERATOR,
            source_message_id=row.source_message_id,
            attempt=row.attempts + 1,
            queue_row_id=row.id,  # so a freshly-posted outcome is persisted (#2)
        )
    await _close_retry(
        repo,
        intake,
        cfg,
        row,
        resolved=resolved,
        now=now,
        done_outcome="done",
        fail_outcome="bumped",
    )


async def run_intake_poller_once(app: FastAPI) -> None:
    """One pass of the intake retry poller (registered in scheduled_jobs.py)."""
    from apps.lab.config import LabConfig
    from apps.lab.repositories.lab_repo import LabRepository
    from apps.lab.services.lab_intake_service import LabIntakeService

    logger.info("lab_intake_poller_started")
    container = app.state.dishka_container
    async with container() as request:
        repo = await request.get(LabRepository)
        registry = await request.get(dict[int, LabConfig])
        intake = await request.get(LabIntakeService)
        await _poll_due(repo, registry, intake, now=now_tashkent())
    logger.info("lab_intake_poller_completed")
