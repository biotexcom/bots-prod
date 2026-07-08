"""Per-send file-intake batching + serialization (item 12, fix-2a §4.12).

A trainee dropping an album or several files in a burst must not spawn racing
per-file tasks (non-deterministic order + a wall of replies). This collector:

- serializes intake per `send_id` via an `asyncio.Lock` (process-local — one
  uvicorn worker, `main.md`) so files land in strict arrival order;
- coalesces a Telegram album (N messages sharing `media_group_id`) into ONE
  leading batch ack, then processes its files in order;
- leaves a single (non-album) drop behaving exactly as before — dispatched
  immediately, just serialized behind any in-flight file for the same send.

Every dispatch runs as a supervised fire-and-forget task (strong-ref set +
done-callback — async-python-patterns); the trainee-facing handler never blocks
on the slow read. `NOTE:` per-file «received» acks are retained (now ordered +
lively per T7) — full received→batch-ack collapse is deferred (would need risky
surgery on the intake reply lifecycle; the leading batch ack + ordered acks
already fix the racing/reorder bug).
"""

from __future__ import annotations

import asyncio
from collections.abc import Coroutine
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

import structlog

from apps.lab.features.board.render import force_uz
from apps.lab.features.board.templates import BoardTemplates

if TYPE_CHECKING:
    from apps.lab.repositories.lab_repo import FileKind
    from apps.lab.services.lab_intake_service import LabIntakeService
    from libs.telegram.group_sender import GroupSender

logger = structlog.get_logger(__name__)

# Debounce window to gather an album's separate messages (Telegram sends no
# "album complete" signal). Module-level so tests can monkeypatch it to 0.
_DEBOUNCE_S = 1.5

# Process-local per-send serialization + rotating ack index; album buffers keyed
# by media_group_id. The lock/seq dicts are bounded: when over the cap the OLDEST
# IDLE (unlocked) entry is evicted — a send that old is long done, so eviction
# never splits an in-flight lock across two tasks.
_MAX_TRACKED_SENDS = 1024
_SEND_LOCKS: dict[int, asyncio.Lock] = {}
_SEND_SEQ: dict[int, int] = {}
_ALBUMS: dict[str, _Album] = {}
# Strong-ref set so the dispatch/flush tasks aren't GC'd mid-flight.
_BATCH_TASKS: set[asyncio.Task[None]] = set()


@dataclass(slots=True)
class _PendingFile:
    file_id: str
    file_kind: FileKind
    mime: str
    source_message_id: int
    operator_id: int


@dataclass(slots=True)
class _Album:
    send_id: int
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


def submit_file(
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
    media_group_id: str | None,
) -> None:
    """Route a premature-file drop through the batcher (sync — the handler stays
    thin). A `media_group_id` (album) buffers behind a debounce; anything else
    dispatches at once, serialized per send."""
    pending = _PendingFile(file_id, file_kind, mime, source_message_id, operator_id)
    if media_group_id is None:
        _spawn(_run_single(intake, send_id, group_id, thread_id, pending))
        return
    album = _ALBUMS.get(media_group_id)
    if album is None:
        album = _Album(send_id=send_id, group_id=group_id, thread_id=thread_id)
        _ALBUMS[media_group_id] = album
        _spawn(_flush_album(intake, sender, media_group_id))
    album.files.append(pending)


async def _run_single(
    intake: LabIntakeService,
    send_id: int,
    group_id: int,
    thread_id: int,
    pending: _PendingFile,
) -> None:
    async with _lock(send_id):
        await intake.intake_file(
            send_id=send_id,
            file_id=pending.file_id,
            file_kind=pending.file_kind,
            mime=pending.mime,
            group_id=group_id,
            thread_id=thread_id,
            operator_id=pending.operator_id,
            source_message_id=pending.source_message_id,
            seq=_next_seq(send_id),
        )


async def _flush_album(
    intake: LabIntakeService, sender: GroupSender, media_group_id: str
) -> None:
    await asyncio.sleep(_DEBOUNCE_S)  # let the album's separate messages arrive
    album = _ALBUMS.pop(media_group_id, None)
    if album is None or not album.files:
        return
    files = album.files
    async with _lock(album.send_id):
        if len(files) > 1:
            force_uz()
            await sender.send_message(
                album.group_id,
                message_thread_id=album.thread_id,
                text=BoardTemplates.batch_ack(len(files)),
                parse_mode=None,
            )
            logger.info(
                "lab_intake_batch_ack", send_id=album.send_id, count=len(files)
            )
        for i, pending in enumerate(files):
            await intake.intake_file(
                send_id=album.send_id,
                file_id=pending.file_id,
                file_kind=pending.file_kind,
                mime=pending.mime,
                group_id=album.group_id,
                thread_id=album.thread_id,
                operator_id=pending.operator_id,
                source_message_id=pending.source_message_id,
                seq=i,
            )


async def drain_pending_batch_intake() -> None:
    """Await the batcher's dispatch/flush tasks (E2E teardown — testing.md §21)."""
    while _BATCH_TASKS:
        await asyncio.gather(*_BATCH_TASKS, return_exceptions=True)
