"""Per-send file-intake burst collector (item 12, fix-2a §4.12; f8c row 24/25 —
silent intake: no anchor, one shared quiet window, one outcome reply posted by
the intake service).

Files dropped in a pack — a Telegram album AND a rapid ungrouped run both
arrive as SEPARATE messages — must not be answered per-file mid-arrival: racing
per-file tasks reorder processing. This collector:

- buffers a send's drops until the pack is COMPLETE — Telegram sends no "pack
  finished" signal, so completeness = a quiet window with no new file
  (`_QUIET_WINDOW_S`, the conductor's one shared 3 s window); the window
  restarts on every arrival;
- then, under the per-send `asyncio.Lock` (process-local — one uvicorn worker,
  `main.md`), processes the files strictly sequentially. The collector posts
  NOTHING itself — the single outcome reply per file is posted by
  `LabIntakeService.intake_file` when processing completes (f8c row 24);
- a lone file is just a pack of one (its outcome appears one quiet-window later
  than before — the accepted cost of never tearing packs apart);
- durability: every drop is JOURNALED at arrival (`journal_drop`, owner
  2026-07-08) — the in-memory buffer is only the pack-shape state, so a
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

from apps.lab.features.board.render import OPERATOR_ROOM_LANGUAGE, force_lang
from apps.lab.services.intake_queue_poller import MIME_BY_KIND
from apps.lab.services.send_locks import send_lock
from libs.flows.topic_turns import QUIET_WINDOW_S

if TYPE_CHECKING:
    from collections.abc import Sequence

    from apps.lab.services.lab_intake_service import LabIntakeService
    from libs.models.enums import FileKind
    from libs.telegram.group_sender import GroupSender

logger = structlog.get_logger(__name__)

# The pack-completeness signal: no new file for this long → the pack is done.
# ONE constant shared with the conductor (f8c row 25). Module-level so tests can
# monkeypatch it to 0.
_QUIET_WINDOW_S = QUIET_WINDOW_S

# Open pack buffers keyed by send_id. Per-send serialization rides the SHARED
# `send_lock` registry (`apps/lab/services/send_locks.py`) — shared because the
# queue poller's retry must queue behind a live flush of the same send.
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


def _spawn(coro: Coroutine[object, object, None], *, context: str) -> None:
    task = asyncio.create_task(coro)
    _BATCH_TASKS.add(task)
    task.add_done_callback(_BATCH_TASKS.discard)
    task.add_done_callback(lambda t: _log_task(t, context))


def _log_task(task: asyncio.Task[None], context: str) -> None:
    if task.cancelled():
        return
    exc = task.exception()
    if exc is not None:
        # intake_file is designed never to raise; anything here is an unexpected
        # fault whose traceback must reach the error topic (logging.md §5).
        # `context` names the send and (for a resubmit) the files in flight, so
        # the topic reader knows WHICH forms need re-asking (Post-work finding).
        logger.error(
            "lab_intake_batch_task_failed",
            context=context,
            error=str(exc),
            exc_info=exc,
        )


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
        _spawn(
            _flush_when_quiet(intake, sender, send_id),
            context=f"flush send={send_id}",
        )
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
    intake: LabIntakeService, _sender: GroupSender, send_id: int
) -> None:
    # `_sender` is kept on the signature for the stable submit_file contract; the
    # collector no longer posts anything (f8c row 24 — the outcome reply is the
    # service's job), so the flush does not use it.
    burst = _BURSTS[send_id]
    seen = -1
    while len(burst.files) != seen:  # the window restarts on every new arrival
        seen = len(burst.files)
        await asyncio.sleep(_QUIET_WINDOW_S)
    # A drop landing from here on starts a NEW pack — it queues behind the lock.
    del _BURSTS[send_id]
    async with send_lock(send_id):
        force_lang(OPERATOR_ROOM_LANGUAGE)
        # Fix 4 (owner 2026-08-09): kick the EYE for the whole pack in parallel
        # BEFORE the sequential ladder — every warm step is idempotent and
        # speculative, so the ladder below stays byte-for-byte the authority.
        await intake.warm_pack(
            send_id,
            [(p.file_id, p.file_kind, p.mime, p.operator_id) for p in burst.files],
        )
        # Process strictly in arrival order, one at a time. Each file's journal
        # row was born at arrival — CAS-claim it first: if the poller reclaimed
        # it meanwhile (a pack buffered past the crash deadline), the poller owns
        # the file and the flush skips it — never two runs.
        for pending in burst.files:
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
                source_message_id=pending.source_message_id,
                queue_row_id=pending.queue_id,
            )


def resubmit_disarmed(
    intake: LabIntakeService,
    *,
    send_id: int,
    group_id: int,
    thread_id: int,
    operator_id: int,
    files: Sequence[tuple[str, FileKind]],
) -> None:
    """Re-run the files a «no mix-up» answer cleared, with the sibling belt off
    (lab-dob-cross-check §4.6a).

    The SECOND entry into this collector — a human's WORD rather than a new
    arrival — and deliberately the same one: it inherits the per-send lock (so a
    pack arriving concurrently queues behind it instead of racing), the
    supervised task set, and the E2E drain. Returns immediately, so the fate
    hook never holds the conductor's turn while files download.

    Everything else about the run is ordinary: the name gate, the DOB gate, the
    rulebook and the slot mapping all run again as CODE. The human's word
    replaces only the missing second signature."""

    async def _run() -> None:
        async with send_lock(send_id):
            force_lang(OPERATOR_ROOM_LANGUAGE)
            for file_id, file_kind in files:
                await intake.intake_file(
                    send_id=send_id,
                    file_id=file_id,
                    file_kind=file_kind,
                    mime=MIME_BY_KIND.get(file_kind, "application/octet-stream"),
                    group_id=group_id,
                    thread_id=thread_id,
                    operator_id=operator_id,
                    # A re-run is not an arrival — there is no message to anchor
                    # the outcome to.
                    source_message_id=None,
                    disarm_sibling_belt=True,
                )

    _spawn(
        _run(),
        context=(f"disarmed-resubmit send={send_id} files={[f for f, _ in files]}"),
    )


async def drain_pending_batch_intake() -> None:
    """Await the flush tasks (E2E teardown — testing.md §21)."""
    while _BATCH_TASKS:
        await asyncio.gather(*_BATCH_TASKS, return_exceptions=True)
        # Awaiting a gather whose tasks all finished earlier completes WITHOUT
        # yielding, so the set-discard done-callbacks would starve and the loop
        # would spin forever on a task that is done but never removed. One
        # explicit yield lets those callbacks empty the set.
        await asyncio.sleep(0)
