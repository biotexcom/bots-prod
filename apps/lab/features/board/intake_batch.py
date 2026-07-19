"""Per-send file-intake burst collector (item 12, fix-2a §4.12; reworked per
owner decision 2026-07-08 — no batch header, no «received» frame).

Files dropped in a pack — a Telegram album AND a rapid ungrouped run both
arrive as SEPARATE messages — must not be answered instantly: an instant reply
wedges between the still-arriving files and tears the pack apart visually, and
racing per-file tasks reorder processing. This collector:

- buffers a send's drops until the pack is COMPLETE — Telegram sends no "pack
  finished" signal, so completeness = a quiet window with no new file
  (`_QUIET_WINDOW_S`); the window restarts on every arrival;
- then, under the per-send `asyncio.Lock` (process-local — one uvicorn worker,
  `main.md`), posts ONE anchor reply under EACH file (arrival order — every
  ladder sits cleanly under its own file) and processes the files strictly
  sequentially; each anchor is the file's single dynamic reply, edited in
  place through ⏳ → 👀 → verdict;
- a lone file is just a pack of one (its ack appears one quiet-window later
  than before — the accepted cost of never tearing packs apart);
- durability: every drop is JOURNALED at arrival (`journal_drop`, owner
  2026-07-08) — the in-memory buffer is only the pack-shape/UX state, so a
  restart mid-window loses nothing (the poller reclaims the rows at their
  crash deadline); at flush each row is CAS-claimed (`claim_buffered`) so the
  flush and the poller never both run one file.

Every flush runs as a supervised fire-and-forget task (strong-ref set +
done-callback — async-python-patterns); the handler never blocks on the read.
"""

from __future__ import annotations

import asyncio
from collections.abc import Coroutine
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

import structlog
from aiogram.exceptions import (
    TelegramBadRequest,
    TelegramForbiddenError,
    TelegramNetworkError,
    TelegramNotFound,
    TelegramServerError,
)
from aiogram.types import ReplyParameters

from apps.lab.features.board.render import force_uz
from apps.lab.features.board.templates import BoardTemplates

if TYPE_CHECKING:
    from apps.lab.repositories.lab_repo import FileKind
    from apps.lab.services.lab_intake_service import LabIntakeService
    from libs.telegram.group_sender import GroupSender

logger = structlog.get_logger(__name__)

# The pack-completeness signal: no new file for this long → the pack is done.
# Module-level so tests can monkeypatch it to 0.
_QUIET_WINDOW_S = 1.5

# Process-local per-send serialization + rotating ack index; open pack buffers
# keyed by send_id. The lock/seq dicts are bounded: when over the cap the
# OLDEST IDLE (unlocked) entry is evicted — a send that old is long done, so
# eviction never splits an in-flight lock across two tasks.
_MAX_TRACKED_SENDS = 1024
_SEND_LOCKS: dict[int, asyncio.Lock] = {}
_SEND_SEQ: dict[int, int] = {}
_BURSTS: dict[int, _Burst] = {}
# Strong-ref set so the flush tasks aren't GC'd mid-flight.
_BATCH_TASKS: set[asyncio.Task[None]] = set()


@dataclass(frozen=True, slots=True, kw_only=True)
class _PendingFile:
    file_id: str
    file_kind: FileKind
    mime: str
    source_message_id: int
    operator_id: int
    # The queue-journal row born at ARRIVAL (`journal_drop`) — the buffered file
    # is durable from the first moment; a restart mid-window loses nothing.
    queue_id: int


@dataclass(frozen=True, slots=True)
class _Burst:
    group_id: int
    thread_id: int
    files: list[_PendingFile] = field(default_factory=list)


def _lock(send_id: int) -> asyncio.Lock:
    lock = _SEND_LOCKS.get(send_id)
    if lock is None:
        _evict_oldest_idle()
        lock = _SEND_LOCKS[send_id] = asyncio.Lock()
    return lock


def _evict_oldest_idle() -> None:
    """Bound the tracking dicts: drop the oldest UNLOCKED lock (+ its seq) when at
    the cap. Only idle entries are evicted, so an in-flight lock is never split."""
    while len(_SEND_LOCKS) >= _MAX_TRACKED_SENDS:
        for sid, held in _SEND_LOCKS.items():
            if not held.locked():
                del _SEND_LOCKS[sid]
                _SEND_SEQ.pop(sid, None)
                break
        else:
            return  # everything is locked (pathological) — do not force-evict


def _next_seq(send_id: int) -> int:
    n = _SEND_SEQ.get(send_id, 0)
    _SEND_SEQ[send_id] = n + 1
    return n


def _spawn(coro: Coroutine[object, object, None]) -> None:
    task = asyncio.create_task(coro)
    _BATCH_TASKS.add(task)
    task.add_done_callback(_BATCH_TASKS.discard)
    task.add_done_callback(_log_task)


def _log_task(task: asyncio.Task[None]) -> None:
    if task.cancelled():
        return
    exc = task.exception()
    if exc is not None:
        # intake_file is designed never to raise; anything here is an unexpected
        # fault whose traceback must reach the error topic (logging.md §5).
        logger.error("lab_intake_batch_task_failed", error=str(exc), exc_info=exc)


async def submit_file(  # noqa: PLR0913
    intake: LabIntakeService,
    sender: GroupSender,
    *,
    send_id: int,
    group_id: int,
    thread_id: int,
    file_id: str,
    file_kind: FileKind,
    mime: str,
    source_message_id: int,
    operator_id: int,
) -> None:
    """Journal the drop (durable BEFORE any buffering — restart-safe), then
    buffer it into the send's current pack; the first drop arms the
    quiet-window flush. First-drop-wins: the pack's `group_id`/`thread_id` come
    from its FIRST file — one send lives in exactly one topic, so later drops
    always carry the same destination."""
    queue_id = await intake.journal_drop(
        send_id=send_id,
        file_id=file_id,
        file_kind=file_kind,
        thread_id=thread_id,
        source_message_id=source_message_id,
    )
    burst = _BURSTS.get(send_id)
    if burst is None:
        burst = _Burst(group_id=group_id, thread_id=thread_id)
        _BURSTS[send_id] = burst
        _spawn(_flush_when_quiet(intake, sender, send_id))
    burst.files.append(
        _PendingFile(
            file_id=file_id,
            file_kind=file_kind,
            mime=mime,
            source_message_id=source_message_id,
            operator_id=operator_id,
            queue_id=queue_id,
        )
    )


async def _flush_when_quiet(
    intake: LabIntakeService, sender: GroupSender, send_id: int
) -> None:
    burst = _BURSTS[send_id]
    seen = -1
    while len(burst.files) != seen:  # the window restarts on every new arrival
        seen = len(burst.files)
        await asyncio.sleep(_QUIET_WINDOW_S)
    # A drop landing from here on starts a NEW pack — it queues behind the lock.
    del _BURSTS[send_id]
    async with _lock(send_id):
        force_uz()
        # 1. Anchor EVERY file first — the pack is fully arrived, so the replies
        # attach cleanly under their files with nothing wedged between.
        staged: list[tuple[_PendingFile, int | None, int]] = []
        for pending in burst.files:
            seq = _next_seq(send_id)
            staged.append(
                (pending, await _post_anchor(sender, burst, pending, seq, send_id), seq)
            )
        # 2. Then process strictly in arrival order, one at a time. Each file's
        # journal row was born at arrival — CAS-claim it first: if the poller
        # reclaimed it meanwhile (a pack buffered past the crash deadline), the
        # poller owns the file and the flush skips it — never two runs.
        for pending, anchor_id, seq in staged:
            if not await intake.claim_buffered(pending.queue_id):
                logger.warning(
                    "lab_intake_flush_skipped_reclaimed",
                    send_id=send_id,
                    file_id=pending.file_id,
                    queue_id=pending.queue_id,
                )
                continue
            await intake.intake_file(
                send_id=send_id,
                file_id=pending.file_id,
                file_kind=pending.file_kind,
                mime=pending.mime,
                group_id=burst.group_id,
                thread_id=burst.thread_id,
                operator_id=pending.operator_id,
                reply_message_id=anchor_id,
                source_message_id=pending.source_message_id,
                queue_row_id=pending.queue_id,
                seq=seq,
            )


async def _post_anchor(
    sender: GroupSender, burst: _Burst, pending: _PendingFile, seq: int, send_id: int
) -> int | None:
    """Birth the file's single dynamic reply (a ⏳ waiting frame) — the intake
    ladder then edits it in place through 👀 to the verdict. ANY Telegram failure
    degrades to None (intake_file self-heals by posting its own reply) — an
    anchor post must never kill the flush task: the pack is journaled only
    inside intake_file, so a task death here would strand EVERY file of the
    pack unjournaled (nothing for the poller to claim) with the earlier anchors
    frozen at ⏳."""
    try:
        msg = await sender.send_message(
            burst.group_id,
            message_thread_id=burst.thread_id,
            text=BoardTemplates.ladder_stage("waiting", seq=seq),
            parse_mode=None,
            reply_parameters=ReplyParameters(
                message_id=pending.source_message_id,
                allow_sending_without_reply=True,
            ),
        )
        return int(msg.message_id)
    except (
        TelegramBadRequest,
        TelegramNotFound,
        TelegramForbiddenError,
        TelegramNetworkError,
        TelegramServerError,
    ) as exc:
        logger.warning(
            "lab_intake_anchor_failed",
            send_id=send_id,
            source_message_id=pending.source_message_id,
            seq=seq,
            error=exc.message,
        )
        return None


async def drain_pending_batch_intake() -> None:
    """Await the flush tasks (E2E teardown — testing.md §21)."""
    while _BATCH_TASKS:
        await asyncio.gather(*_BATCH_TASKS, return_exceptions=True)
        # Awaiting a gather whose tasks all finished earlier completes WITHOUT
        # yielding, so the set-discard done-callbacks would starve and the loop
        # would spin forever on a task that is done but never removed. One
        # explicit yield lets those callbacks empty the set.
        await asyncio.sleep(0)
