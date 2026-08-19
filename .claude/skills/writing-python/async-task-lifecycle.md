# Async task lifecycle, synchronization and shutdown

## Contents

- [Task Lifecycle](#task-lifecycle)
- [Synchronization Primitives](#synchronization-primitives)
- [contextvars Across Tasks](#contextvars-across-tasks)
- [Queue.shutdown (3.13)](#queueshutdown-313)
- [Eager Task Factory](#eager-task-factory)
- [Graceful Shutdown](#graceful-shutdown)
- [Async Generators](#async-generators)
- [Common Mistakes](#common-mistakes)
- [References](#references)

## Task Lifecycle

### No Fire-and-Forget Tasks

The event loop holds only **weak references** to tasks — this is not a Python 3.12 change; the same "Important" note with this exact phrasing is already present verbatim in the Python 3.11 asyncio-task docs, and the underlying GC-disappearance warning goes back to the 3.9 docs. A bare `create_task()` without a strong reference can be garbage-collected mid-execution — the task silently disappears.

```python
# ❌ Task may be garbage-collected before completing
asyncio.create_task(send_notification(user_id))

# ✅ Option 1: await it
await send_notification(user_id)

# ✅ Option 2: TaskGroup (preferred for parallel work)
async with asyncio.TaskGroup() as tg:
    tg.create_task(send_notification(user_id))
    tg.create_task(update_stats(user_id))

# ✅ Option 3: strong reference set (when you truly need background tasks)
_pending: set[asyncio.Task] = set()

task = asyncio.create_task(send_notification(user_id), name=f"notify-{user_id}")
_pending.add(task)
task.add_done_callback(_pending.discard)
```

The `set()` + `add_done_callback(set.discard)` pattern is the canonical way to keep background tasks alive. The set maintains a strong reference; the callback removes it when the task completes.

### Named Tasks

Always name tasks in production code — it makes `asyncio.all_tasks()` useful during incidents:

```python
task = asyncio.create_task(process(item), name=f"process-{item.id}")

# Inspect running tasks during debugging / health checks
for t in asyncio.all_tasks():
    if not t.done():
        log.debug("active_task", name=t.get_name())
```

## Synchronization Primitives

Async code can have race conditions: any `await` is a potential context switch.

### Lock — Exclusive Access

```python
lock = asyncio.Lock()

async def update_balance(user_id: int, amount: int) -> None:
    async with lock:  # only one coroutine at a time
        balance = await db.get_balance(user_id)
        await db.set_balance(user_id, balance + amount)
```

Without the lock, two concurrent calls can read the same balance, both add, and one update overwrites the other.

### Semaphore — Bounded Concurrency

```python
sem = asyncio.Semaphore(10)  # max 10 concurrent

async def bounded_fetch(url: str) -> str:
    async with sem:
        return await http_client.get(url)

async with asyncio.TaskGroup() as tg:
    tasks = [tg.create_task(bounded_fetch(u)) for u in urls]
```

Use Semaphore to respect API rate limits, connection pool sizes, or downstream capacity.

### Event — Signal Between Coroutines

```python
shutdown_event = asyncio.Event()

async def worker():
    while not shutdown_event.is_set():
        await process_next()
        await asyncio.sleep(1)

async def trigger_shutdown():
    shutdown_event.set()  # all waiters unblock immediately
```

**Key rules:**
- Async primitives are NOT thread-safe — don't share them with `to_thread()` calls
- No `timeout` parameter — wrap with `async with asyncio.timeout(5): await lock.acquire()`
- `Lock` and `Semaphore` are reentrant-unsafe — same coroutine acquiring twice = deadlock

## contextvars Across Tasks

`asyncio.create_task()` copies the current context automatically. Changes in the child don't affect the parent.

```python
from structlog.contextvars import bind_contextvars

bind_contextvars(request_id="abc")

async def child():
    # Has request_id="abc" (copied from parent)
    bind_contextvars(child_specific="xyz")
    # Parent does NOT see child_specific

task = asyncio.create_task(child())
```

**`to_thread()` also copies context.** `run_in_executor()` does NOT — this is the main reason to prefer `to_thread()`.

## Queue.shutdown (3.13)

Replaces the sentinel pattern for producer-consumer termination:

```python
async def producer_consumer(items: list[Item]) -> None:
    queue: asyncio.Queue[Item] = asyncio.Queue(maxsize=10)

    async def producer():
        for item in items:
            await queue.put(item)
        queue.shutdown()  # no sentinel needed

    async def consumer():
        try:
            while True:
                item = await queue.get()
                await process(item)
        except asyncio.QueueShutDown:
            pass  # clean exit

    async with asyncio.TaskGroup() as tg:
        tg.create_task(producer())
        tg.create_task(consumer())
```

`shutdown(immediate=True)` drains the queue immediately — unprocessed items are dropped.

## Eager Task Factory

For tasks that often complete synchronously (cached lookups, pre-resolved values), `eager_task_factory` skips scheduling overhead.

```python
# At startup
loop = asyncio.get_running_loop()
loop.set_task_factory(asyncio.eager_task_factory)
```

2-5x faster for tasks that resolve without awaiting I/O. No behavior change for tasks that do await.

## Graceful Shutdown

```python
import signal

async def main():
    loop = asyncio.get_running_loop()
    shutdown_event = asyncio.Event()

    loop.add_signal_handler(signal.SIGTERM, shutdown_event.set)
    loop.add_signal_handler(signal.SIGINT, shutdown_event.set)

    # Phase 1: run until signal
    server_task = asyncio.create_task(run_server(), name="server")
    await shutdown_event.wait()

    # Phase 2: drain in-flight work
    server_task.cancel()
    try:
        async with asyncio.timeout(30):  # grace period
            await server_task
    except (asyncio.CancelledError, TimeoutError):
        pass

    # Phase 3: cleanup
    await close_connections()
```

For production shutdown with request draining and health checks: see `async-production-patterns.md`.

## Async Generators

Always use `contextlib.aclosing()` — without it, if iteration stops early, the generator's `finally` block never runs and resources leak.

```python
from contextlib import aclosing

async def stream_records():
    async with aclosing(fetch_pages()) as pages:
        async for page in pages:
            yield page
```

## Common Mistakes

| Mistake | Fix |
|---------|-----|
| Bare `asyncio.create_task()` without strong reference | Use TaskGroup, or `set()` + `add_done_callback(set.discard)` |
| `asyncio.wait_for()` for timeouts | Use `asyncio.timeout()` context manager |
| `except Exception` catching CancelledError | CancelledError is BaseException — use specific exception types |
| `time.sleep()` in async code | Use `await asyncio.sleep()` |
| Sync file I/O in async function | Use `await asyncio.to_thread(...)` |
| Not re-raising CancelledError after cleanup | Always `raise` after cleanup in `except CancelledError` |
| Bare `except:` in async code | Catches CancelledError + KeyboardInterrupt — use `except Exception:` |
| Shared mutable state without Lock | Any `await` is a potential context switch — use `asyncio.Lock()` |
| `shield()` inside `asyncio.timeout()` | Creates orphaned tasks — the shielded op outlives the timeout scope |
| Sentinel values for queue termination | Use `queue.shutdown()` (3.13+) |

## References

- `async-taskgroup-patterns.md` — fan-out, semaphore-limited, nested groups, producer-consumer
- `async-cancellation.md` — CancelledError, shield gotchas, cleanup, uncancel()
- `async-production-patterns.md` — shutdown sequences, backpressure, deadline propagation
- `async-testing.md` — pytest-asyncio, AsyncMock, testing TaskGroup/timeout/cancellation
