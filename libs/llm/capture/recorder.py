"""DialogRecorder + DialogHandle — the ONE writer of brain_dialogs (ф2 §4.4).

Write path (D2): seq is assigned SYNCHRONOUSLY in memory; every DB write is
enqueued onto the handle's FIFO queue and performed by one consumer task per
handle (strong ref on the recorder, done-callback logs). Every repo call is
wrapped narrow and DROPPED on failure — capture never retries and never
touches the answer path. Restart (D7): the handle is memory-only; the next
open() re-attaches by flow_run_id (UNIQUE) and continues from max(seq)."""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING, Any

import asyncpg
import structlog

from libs.llm.capture.model import (
    DialogMeta,
    DialogOutcome,
    TurnActor,
    TurnKind,
    TurnRow,
)

if TYPE_CHECKING:
    from libs.llm.capture.repo import BrainDialogsRepo
    from libs.models.enums import Surface

logger = structlog.get_logger(__name__)

_SWALLOWED = (asyncpg.PostgresError, asyncpg.InterfaceError, OSError)

# Queue ops: ("turn", seq, actor, actor_id, kind, payload) |
# ("amend", seq, extra) | ("merge", extra) | ("close", outcome)
type _Op = tuple[Any, ...]


class DialogHandle:
    """One open dialog: assigns seq synchronously and enqueues every DB write."""

    __slots__ = (
        "_closed",
        "_dialog_id",
        "_last_seq_by_kind",
        "_merged",
        "_meta",
        "_queue",
        "_seq",
    )

    def __init__(self, dialog_id: int, max_seq: int, meta: DialogMeta) -> None:
        self._dialog_id = dialog_id
        self._seq = max_seq
        self._meta = meta
        self._queue: asyncio.Queue[_Op] = asyncio.Queue()
        self._last_seq_by_kind: dict[TurnKind, int] = {}
        self._merged = False
        self._closed = False

    @property
    def dialog_id(self) -> int:
        return self._dialog_id

    @property
    def meta(self) -> DialogMeta:
        return self._meta

    @property
    def is_closed(self) -> bool:
        return self._closed

    def record_turn(
        self,
        actor: TurnActor,
        kind: TurnKind,
        payload: dict[str, Any],
        *,
        actor_id: int | None = None,
    ) -> int:
        """Assign the next seq (synchronously) and enqueue the turn insert."""
        self._seq += 1
        self._last_seq_by_kind[kind] = self._seq
        self._enqueue(("turn", self._seq, actor.value, actor_id, kind.value, payload))
        return self._seq

    def _enqueue(self, op: _Op) -> None:
        """Enqueue one write, DROPPING it if this handle already closed (its
        queue is shut). A close race — open() displacing a stale handle whose
        orphaned fire-and-forget stream still writes — must be harmless, never
        an exception escaping onto the answer path (silent-failure review)."""
        try:
            self._queue.put_nowait(op)
        except asyncio.QueueShutDown:
            logger.debug("dialog_capture_write_after_close", dialog_id=self._dialog_id)

    def amend_last(self, kind: TurnKind, extra: dict[str, Any]) -> None:
        """Merge `extra` into the last turn of `kind` (O1 `shown`); warn if none."""
        seq = self._last_seq_by_kind.get(kind)
        if seq is None:
            logger.warning(
                "dialog_capture_amend_miss",
                dialog_id=self._dialog_id,
                kind=kind.value,
            )
            return
        self._enqueue(("amend", seq, extra))

    def merge_context_once(self, extra: dict[str, Any]) -> None:
        """Merge `extra` into the dialog context exactly once (TOAST discipline)."""
        if self._merged:
            return
        self._merged = True
        self._enqueue(("merge", extra))

    def close(self, outcome: DialogOutcome) -> None:
        """Enqueue the terminal close + shut the queue (idempotent per handle)."""
        if self._closed:
            return
        self._closed = True
        self._queue.put_nowait(("close", outcome.value))
        self._queue.shutdown()  # consumer drains the queue, then exits
        logger.info(
            "dialog_capture_closed",
            dialog_id=self._dialog_id,
            outcome=outcome.value,
            turns=self._seq,
        )


class DialogRecorder:
    """The ONE writer of brain_dialogs: opens handles + owns the drop-on-fail policy."""

    __slots__ = ("_consumers", "_open_by_key", "_repo")

    def __init__(self, repo: BrainDialogsRepo) -> None:
        self._repo = repo
        self._open_by_key: dict[tuple[str, int, int], DialogHandle] = {}
        # Every live consumer task → its handle. Registered AND unregistered
        # (automint / lab-intake) handles are here, so drain() flushes them all.
        self._consumers: dict[asyncio.Task[None], DialogHandle] = {}

    async def open(self, meta: DialogMeta, *, register: bool = True) -> DialogHandle:
        """Find-or-create the dialog + start its consumer; reuse a same-flow handle."""
        if register:
            existing = self._open_by_key.get(meta.registry_key)
            if existing is not None and existing.meta.flow_run_id == meta.flow_run_id:
                return existing  # same dialog, next turn — reuse
        dialog_id, max_seq = await self._repo.find_or_create(meta)
        handle = DialogHandle(dialog_id, max_seq, meta)
        if register:
            # Re-check AFTER the await: a concurrent open() for the same key can
            # register a different-flow handle while find_or_create awaited (two
            # lab operators in one topic — dialog_key is topic-scoped, but FSM
            # isolation is per-operator). Close whichever handle we displace so it
            # is never orphaned (a stale handle left open forever). Last writer
            # wins the key; its late writes are dropped by _enqueue's shut guard.
            prior = self._open_by_key.get(meta.registry_key)
            if prior is not None and prior.meta.flow_run_id != meta.flow_run_id:
                logger.warning(
                    "dialog_capture_handle_overwritten",
                    key=meta.registry_key,
                    old_flow_run_id=prior.meta.flow_run_id,
                )
                prior.close(DialogOutcome.CANCELLED)
            self._open_by_key[meta.registry_key] = handle
        task = asyncio.create_task(
            self._consume(handle), name=f"dialog-capture-{dialog_id}"
        )
        self._consumers[task] = handle
        task.add_done_callback(self._on_consumer_done)
        logger.info(
            "dialog_capture_opened",
            dialog_id=dialog_id,
            surface=meta.surface.value,
            flow_run_id=meta.flow_run_id,
            automint=bool(meta.context.get("automint")),
            registered=register,
        )
        return handle

    async def try_open(
        self, meta: DialogMeta, *, register: bool = True
    ) -> DialogHandle | None:
        """open() that DEGRADES to None on a DB failure — the answer path must
        never break because capture could not open its dialog (D2). Callers on
        the reply path (engine automint, frame feed_input) use THIS, not open()."""
        try:
            return await self.open(meta, register=register)
        except _SWALLOWED:
            logger.exception("dialog_capture_open_failed", flow_run_id=meta.flow_run_id)
            return None

    def close_for(
        self,
        surface: Surface,
        dialog_key: int,
        operator_id: int,
        outcome: DialogOutcome,
    ) -> None:
        """Pop + close a registered handle by its Variant-A triple key; no-op when
        absent (over-callable, mirrors leave_claude_surface semantics). The
        `operator_id` scopes the key so only the operator who opened the dialog can
        close it (two operators in one topic never share a slot)."""
        handle = self._open_by_key.pop((surface.value, dialog_key, operator_id), None)
        if handle is not None:
            handle.close(outcome)

    def close_meta(self, meta: DialogMeta, outcome: DialogOutcome) -> None:
        """Close via the SAME `meta.registry_key` open() registered under (ф3
        carry-in 3: single source — open-key and close-key can never drift). No-op
        when absent."""
        handle = self._open_by_key.pop(meta.registry_key, None)
        if handle is not None:
            handle.close(outcome)

    async def drain(self) -> None:
        """Await every pending write of every live handle, then stop the
        consumers. Called by the provider teardown so in-flight turns land
        before the pool closes. Registered AND unregistered (automint /
        lab-intake) handles are flushed — the cancel sweep only stops the idle
        consumers of never-closed (abandoned) dialogs."""
        queues = [h._queue for h in self._consumers.values()]
        if queues:
            await asyncio.gather(*(q.join() for q in queues))
        for task in list(self._consumers):
            if not task.done():
                task.cancel()
        await asyncio.gather(*self._consumers, return_exceptions=True)

    async def _consume(self, handle: DialogHandle) -> None:
        while True:
            try:
                op = await handle._queue.get()
            except asyncio.QueueShutDown:
                return
            try:
                await self._apply(handle.dialog_id, op)
            except _SWALLOWED:
                logger.exception(
                    "dialog_capture_write_failed",
                    dialog_id=handle.dialog_id,
                    op=op[0],
                )
            finally:
                handle._queue.task_done()

    async def _apply(self, dialog_id: int, op: _Op) -> None:
        match op:
            case ("turn", seq, actor, actor_id, kind, payload):
                await self._repo.insert_turn(
                    TurnRow(dialog_id, seq, actor, actor_id, kind, payload)
                )
            case ("amend", seq, extra):
                await self._repo.amend_turn_payload(dialog_id, seq, extra)
            case ("merge", extra):
                await self._repo.merge_context(dialog_id, extra)
            case ("close", outcome):
                await self._repo.close(dialog_id, outcome)
            case _:  # unreachable in correct code — a producer enqueued a bad op
                logger.error(
                    "dialog_capture_unknown_op",
                    dialog_id=dialog_id,
                    op_tag=op[0] if op else None,
                )

    def _on_consumer_done(self, task: asyncio.Task[None]) -> None:
        handle = self._consumers.pop(task, None)
        if not task.cancelled() and task.exception() is not None:
            logger.error(
                "dialog_capture_consumer_crashed",
                task=task.get_name(),
                exc_info=task.exception(),
            )
            # A crashed consumer no longer drains its queue: evict the handle
            # from the registry so a later open() re-attaches fresh instead of
            # enqueuing into a queue nobody serves (silent-failure review). Only
            # evict if it is STILL the registered handle — never a newer one.
            if handle is not None:
                key = handle.meta.registry_key
                if self._open_by_key.get(key) is handle:
                    del self._open_by_key[key]
