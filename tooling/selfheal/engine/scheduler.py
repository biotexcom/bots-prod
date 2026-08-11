"""The pull scheduler that replaced the barrier waves (design ee25a8030 §4.6).

The old shape packed repairs into non-overlapping BATCHES and ran each batch
inside its own `TaskGroup` — a barrier. One 20-minute hook repair therefore
idled the other three workers for 20 minutes. Here a freed worker instead
pulls the next row that conflicts with nothing currently in flight.

Callbacks, not a class the caller subclasses: the scheduler knows nothing
about repairs, the store or the tally, so it imports NOTHING from the
conductor and stays a concurrency primitive its caller composes.
"""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable, Sequence

import structlog

from tooling.selfheal.engine.repair_queue import pick_next_ready

logger = structlog.get_logger(__name__)


class _ReadyQueue[T]:
    """The shared state of ONE `run_ready_queue` call, behind its condition.

    A small object rather than closures: every worker reads and mutates the
    same pending list, lease set and drain flag, and one place that owns them
    is what keeps the invariants (D22 order, lease exclusivity, a single
    drain) readable.
    """

    __slots__ = (
        "_condition",
        "_drained",
        "_in_flight",
        "_keys",
        "_on_skipped",
        "_pending",
        "_should_stop",
    )

    _pending: list[T]
    _keys: list[frozenset[str]]
    _in_flight: set[str]
    _condition: asyncio.Condition
    _drained: bool
    _should_stop: Callable[[], bool]
    _on_skipped: Callable[[Sequence[T]], None]

    def __init__(
        self,
        items: Sequence[T],
        *,
        conflict_key: Callable[[T], frozenset[str]],
        should_stop: Callable[[], bool],
        on_skipped: Callable[[Sequence[T]], None],
    ) -> None:
        self._pending = list(items)
        self._keys = [conflict_key(item) for item in items]
        self._in_flight = set()
        self._condition = asyncio.Condition()
        self._drained = False
        self._should_stop = should_stop
        self._on_skipped = on_skipped

    async def take(self) -> tuple[T, frozenset[str]] | None:
        """The next runnable item with its lease; None when the caller is done."""
        async with self._condition:
            while True:
                if self._should_stop():
                    self._drain()
                    self._condition.notify_all()
                    return None
                if not self._pending:
                    return None
                index = pick_next_ready(self._keys, self._in_flight)
                if index is not None:
                    lease = self._keys.pop(index)
                    self._in_flight.update(lease)
                    return self._pending.pop(index), lease
                # Everything left conflicts with live work: wait for a release
                # rather than spin. This cannot deadlock — whoever holds the
                # conflicting lease will release it and notify.
                await self._condition.wait()

    async def release(self, lease: frozenset[str]) -> None:
        """Give the paths back and wake whoever was waiting for them."""
        async with self._condition:
            # Releasing paths nobody holds means a caller bug is corrupting
            # the exclusivity invariant — crash loud, never limp on.
            assert lease <= self._in_flight, f"lease not held: {lease}"
            self._in_flight.difference_update(lease)
            self._condition.notify_all()

    def _drain(self) -> None:
        """Hand the untouched remainder over ONCE — the honest remainder."""
        if self._drained or not self._pending:
            return
        self._drained = True
        self._on_skipped(list(self._pending))
        self._pending.clear()
        self._keys.clear()


async def _work[T](
    queue: _ReadyQueue[T],
    process: Callable[[T, int], Awaitable[None]],
    worker_n: int,
) -> None:
    """One worker: pull, process, release — until the queue is done."""
    while True:
        taken = await queue.take()
        if taken is None:
            return
        item, lease = taken
        try:
            await process(item, worker_n)
        except Exception:
            # One row's failure is that row's business (the caller records
            # it); the queue must keep draining.
            logger.exception("ready_queue_item_failed", worker_n=worker_n)
        finally:
            await queue.release(lease)


async def run_ready_queue[T](
    items: Sequence[T],
    *,
    workers: int,
    conflict_key: Callable[[T], frozenset[str]],
    process: Callable[[T, int], Awaitable[None]],
    should_stop: Callable[[], bool],
    on_skipped: Callable[[Sequence[T]], None],
) -> None:
    """Work `items` with `workers` pullers, never running two that conflict.

    `should_stop` is asked before every pull — the budget or environment fuse
    — and when it answers True the remainder is drained through `on_skipped`
    ONCE, so the run's honest remainder counts every row exactly once.
    `worker_n` is the slot number: it names branches and `PG_TEST_NS`, so two
    live items always carry different ones.
    """
    queue = _ReadyQueue(
        items,
        conflict_key=conflict_key,
        should_stop=should_stop,
        on_skipped=on_skipped,
    )
    async with asyncio.TaskGroup() as group:
        for worker_n in range(max(1, workers)):
            group.create_task(
                _work(queue, process, worker_n), name=f"selfheal-worker-{worker_n}"
            )
