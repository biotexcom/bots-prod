# Production Async Patterns

## Contents

- [Graceful Shutdown with Signal Handling](#graceful-shutdown-with-signal-handling)
- [Deadline Propagation via ContextVar](#deadline-propagation-via-contextvar)
- [Backpressure](#backpressure)
- [Health Check Integration](#health-check-integration)
- [Background Task Registry](#background-task-registry)
- [CancellableSleep](#cancellablesleep)

## Graceful Shutdown with Signal Handling

Three-phase termination: stop accepting → drain in-flight → force-cancel.

```python
import asyncio
import signal

async def main():
    loop = asyncio.get_running_loop()
    shutdown_event = asyncio.Event()

    loop.add_signal_handler(signal.SIGTERM, shutdown_event.set)
    loop.add_signal_handler(signal.SIGINT, shutdown_event.set)

    _pending: set[asyncio.Task] = set()
    server_task = asyncio.create_task(run_server(), name="server")
    _pending.add(server_task)
    server_task.add_done_callback(_pending.discard)

    # Phase 1: run until signal
    await shutdown_event.wait()

    # Phase 2: drain in-flight work with deadline
    for task in list(_pending):
        task.cancel()
    try:
        async with asyncio.timeout(30):  # match container grace period
            await asyncio.gather(*_pending, return_exceptions=True)
    except TimeoutError:
        pass  # Phase 3: force-cancelled by timeout

    # Phase 3: cleanup resources
    await close_connections()
```

## Deadline Propagation via ContextVar

Nested `asyncio.timeout()` contexts don't respect the outer deadline — each has its own clock. Use a ContextVar to propagate a single deadline through nested calls:

```python
from contextvars import ContextVar

_deadline: ContextVar[float | None] = ContextVar("deadline", default=None)

def remaining_time() -> float | None:
    deadline = _deadline.get()
    if deadline is None:
        return None
    remaining = deadline - asyncio.get_running_loop().time()
    return max(0.0, remaining)

async def call_with_deadline(timeout: float):
    """Set deadline once at the entry point."""
    deadline = asyncio.get_running_loop().time() + timeout
    _deadline.set(deadline)
    async with asyncio.timeout(timeout):
        await step_a()
        await step_b()

async def step_a():
    """Inner steps use remaining time, not a fresh timeout."""
    rem = remaining_time()
    async with asyncio.timeout(rem):
        await external_api_call()
```

## Backpressure

When producers generate work faster than consumers process it, memory grows unbounded. Two patterns:

### Bounded Queue with High/Low Water Marks

```python
class BoundedProcessor:
    def __init__(self, max_size: int = 1000):
        self._queue: asyncio.Queue[Item] = asyncio.Queue(maxsize=max_size)
        self._backpressure = asyncio.Event()
        self._backpressure.set()  # initially open
        self._high_water = int(max_size * 0.8)
        self._low_water = int(max_size * 0.2)

    async def put(self, item: Item) -> None:
        if self._queue.qsize() >= self._high_water:
            self._backpressure.clear()
        await self._backpressure.wait()  # blocks when above high water
        await self._queue.put(item)

    async def _consumer(self) -> None:
        while True:
            item = await self._queue.get()
            await process(item)
            if self._queue.qsize() <= self._low_water:
                self._backpressure.set()  # unblock producers
```

### Semaphore Aligned to Downstream Capacity

Set semaphore limit at or below what the downstream service can handle:

```python
# If DB pool has 20 connections, don't launch 100 concurrent queries
db_sem = asyncio.Semaphore(15)  # leave headroom

async def query(sql: str) -> list[Row]:
    async with db_sem:
        return await db.execute(sql)
```

## Health Check Integration

Expose async capacity metrics, not just process liveness:

```python
async def health_check() -> dict:
    return {
        "healthy": not shutdown_event.is_set(),
        "active_tasks": len(_pending),
        "queue_size": queue.qsize(),
        "semaphore_available": sem._value,  # noqa: SLF001
    }
```

Load balancers can route away from overloaded instances based on these metrics.

## Background Task Registry

For services that need long-running background tasks (pollers, watchers):

```python
class TaskRegistry:
    __slots__ = ("_tasks",)

    def __init__(self) -> None:
        self._tasks: dict[str, asyncio.Task] = {}

    def start(self, name: str, coro) -> asyncio.Task:
        if name in self._tasks and not self._tasks[name].done():
            return self._tasks[name]  # already running
        task = asyncio.create_task(coro, name=name)
        self._tasks[name] = task
        task.add_done_callback(lambda t: self._tasks.pop(name, None))
        return task

    async def cancel_all(self) -> None:
        for task in self._tasks.values():
            task.cancel()
        await asyncio.gather(*self._tasks.values(), return_exceptions=True)
        self._tasks.clear()

    def active(self) -> list[str]:
        return [name for name, t in self._tasks.items() if not t.done()]
```

## CancellableSleep

Standard `asyncio.sleep()` in background loops delays shutdown. Use a cancellable sleep:

```python
class CancellableSleep:
    __slots__ = ("_sleeps",)

    def __init__(self) -> None:
        self._sleeps: set[asyncio.Task] = set()

    async def sleep(self, seconds: float) -> None:
        task = asyncio.current_task()
        assert task is not None
        self._sleeps.add(task)
        try:
            await asyncio.sleep(seconds)
        except asyncio.CancelledError:
            raise
        finally:
            self._sleeps.discard(task)

    def cancel_all(self) -> None:
        for task in self._sleeps:
            task.cancel()
```

Register `sleeps.cancel_all()` in your shutdown handler so background loops exit immediately instead of waiting for their next sleep to expire.
