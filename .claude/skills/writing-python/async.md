# Async Python Patterns (3.13)

## Contents

- [Overview](#overview)
- [TaskGroup (Structured Concurrency)](#taskgroup-structured-concurrency)
- [as_completed (Process Results As They Arrive)](#as-completed-process-results-as-they-arrive)
- [Timeouts](#timeouts)
- [Cancellation](#cancellation)
- [Never Block the Event Loop](#never-block-the-event-loop)

## Overview

Modern Python async uses structured concurrency: every task has a clear owner, errors propagate, and nothing is fire-and-forget. `TaskGroup` replaces `gather()` for parallel work. `asyncio.timeout()` replaces `wait_for()`. `Queue.shutdown()` replaces sentinel patterns.

## TaskGroup (Structured Concurrency)

`TaskGroup` is the primary tool for parallel async work. Unlike `gather()`, it cancels all tasks if any task raises.

```python
async def fetch_all(contact_ids: list[int]) -> list[Contact]:
    async with asyncio.TaskGroup() as tg:
        tasks = [tg.create_task(fetch(cid), name=f"fetch-{cid}") for cid in contact_ids]
    return [t.result() for t in tasks]
```

### TaskGroup vs gather

| Feature | `TaskGroup` | `gather()` |
|---------|-------------|------------|
| Error handling | Cancels all on first error, raises `ExceptionGroup` | `return_exceptions=True` mixes results/errors |
| Cancellation | Structured — all tasks cancelled on exit | Manual — must cancel individually |
| Scope | Context manager — clear lifetime | Floating — no clear ownership |
| Use when | Default choice for parallel work | Need partial results despite errors |

### Handling ExceptionGroup

```python
try:
    async with asyncio.TaskGroup() as tg:
        tg.create_task(risky_a())
        tg.create_task(risky_b())
except* ValueError as eg:
    for exc in eg.exceptions:
        log.warning("value_error", error=str(exc))
except* OSError as eg:
    for exc in eg.exceptions:
        log.error("os_error", error=str(exc))
```

For detailed TaskGroup patterns (fan-out, semaphore-limited, nested, producer-consumer): see `async-taskgroup-patterns.md`.

## as_completed (Process Results As They Arrive)

When you need results in completion order rather than all-or-nothing:

```python
async def fetch_fastest(urls: list[str]) -> list[Response]:
    tasks = [asyncio.create_task(fetch(u), name=f"fetch-{u}") for u in urls]
    results: list[Response] = []
    async for task in asyncio.as_completed(tasks):
        result = await task  # yields original Task objects (3.13+)
        results.append(result)
        log.info("completed", task_name=task.get_name())
    return results
```

**3.13 improvement:** `as_completed()` now yields the original Task/Future objects you passed in (not wrapper coroutines). This makes it easy to associate results with their source tasks.

| Pattern | Use when |
|---------|----------|
| `TaskGroup` | All tasks must succeed, cancel on first error |
| `as_completed()` | Process results incrementally, order doesn't matter |
| `asyncio.wait()` | Fine-grained control: `FIRST_COMPLETED`, `FIRST_EXCEPTION` |
| `gather()` | Need partial results despite errors |

### asyncio.wait — First-to-Complete Racing

```python
async def fetch_with_fallback(primary_url: str, fallback_url: str) -> Response:
    tasks = {
        asyncio.create_task(fetch(primary_url), name="primary"),
        asyncio.create_task(fetch(fallback_url), name="fallback"),
    }
    done, pending = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
    for task in pending:
        task.cancel()  # cancel the loser
    return done.pop().result()
```

## Timeouts

**Always use `asyncio.timeout()`**, not `asyncio.wait_for()`.

```python
async def call_with_timeout(url: str) -> Response:
    async with asyncio.timeout(10):
        return await http_client.get(url)
    # Raises TimeoutError on expiry
```

Why not `wait_for()`: it creates an extra task internally, has subtle cancellation edge cases, and is less composable.

### Nested timeouts

```python
async with asyncio.timeout(30):  # overall deadline
    result_a = await step_a()
    async with asyncio.timeout(5):  # per-step deadline
        result_b = await step_b()
```

The inner timeout fires first. The outer timeout is the hard deadline.

## Cancellation

`CancelledError` is a `BaseException` (since 3.8). Never catch it with bare `except Exception`.

```python
async def worker():
    try:
        await long_operation()
    except asyncio.CancelledError:
        await cleanup()  # release resources — keep it short
        raise  # ALWAYS re-raise CancelledError
```

### Shield

Protect a critical operation from cancellation:

```python
async def save_and_notify(data):
    try:
        result = await asyncio.shield(db.save(data))
    except asyncio.CancelledError:
        # db.save() is still running (shielded), but WE were cancelled
        raise  # propagate cancellation
    await notify_user(result)
```

**Gotchas:**
- `shield()` only protects the inner coroutine — the outer `await` still raises `CancelledError`
- Inside `asyncio.timeout()`, shield creates orphaned tasks (the timeout cancels the outer await, but the shielded inner task runs without anyone awaiting it)
- During event loop shutdown, shield doesn't help — `loop.close()` cancels everything
- Shield escapes TaskGroup's structured concurrency — the shielded task outlives the group

For detailed cancellation patterns: see `async-cancellation.md`.

## Never Block the Event Loop

Any CPU-bound or sync I/O call > 1ms blocks all async tasks.

```python
# ❌ Blocks event loop
data = open("big_file.csv").read()
result = json.loads(huge_string)

# ✅ Run in thread pool
data = await asyncio.to_thread(Path("big_file.csv").read_text)
result = await asyncio.to_thread(json.loads, huge_string)
```

Common blocking calls: file I/O, `time.sleep()`, CPU-heavy computation, synchronous HTTP libraries.

### to_thread vs run_in_executor

| Feature | `asyncio.to_thread()` | `loop.run_in_executor()` |
|---------|----------------------|--------------------------|
| Contextvars | Copies automatically | Does NOT copy |
| Executor | Always default ThreadPoolExecutor | Any executor (including ProcessPoolExecutor) |
| API | Simple: `await to_thread(fn, *args)` | Verbose: `await loop.run_in_executor(executor, fn)` |
| Use when | Default for sync I/O offloading | Need ProcessPoolExecutor for CPU-bound, or custom executor |

**Yield control explicitly** with `await asyncio.sleep(0)` — useful in tight async loops that rarely hit an `await` point.

### Debug mode — detect blocking calls

```python
asyncio.run(main(), debug=True)  # or PYTHONASYNCIODEBUG=1
```

Debug mode logs callbacks taking > 100ms (tunable via `loop.slow_callback_duration`), warns about unawaited coroutines, and records source tracebacks for created tasks. ~10-20% overhead — use in dev/staging.
