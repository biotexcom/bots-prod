# Async errors — cancellation, fire-and-forget and timeouts

## Contents

- [CancelledError](#cancellederror)
- [Fire-and-Forget Safety](#fire-and-forget-safety)
- [Timeout Patterns](#timeout-patterns)
- [Background Task Error Handling](#background-task-error-handling)

## CancelledError

`CancelledError` is a `BaseException` (not `Exception`). It's the mechanism Python uses to cancel async tasks. Three rules:

### 1. Never swallow CancelledError

```python
# WRONG — task hangs forever, blocks shutdown
try:
    await some_operation()
except asyncio.CancelledError:
    pass  # Swallowed! Task never finishes.

# RIGHT — cleanup then re-raise
try:
    await some_operation()
except asyncio.CancelledError:
    await cleanup_resources()
    raise  # Always re-raise
```

### 2. except Exception doesn't catch it (good)

Because `CancelledError` is `BaseException`, a regular `except Exception` block won't catch it. This is by design — cancellation should propagate through business logic without interference:

```python
# This is SAFE — CancelledError passes through
try:
    result = await fetch_data()
except Exception as e:
    logger.error("fetch_failed", error=str(e))
    # CancelledError is NOT caught here — it propagates correctly
```

### 3. Bare except catches it (bad)

```python
# DANGEROUS — catches CancelledError, KeyboardInterrupt, SystemExit
try:
    await some_operation()
except:  # Bare except
    pass  # Swallows everything including cancellation
```

## Fire-and-Forget Safety

Bare `asyncio.create_task()` without awaiting is dangerous: if the task raises an exception, it's silently lost. If the task is garbage-collected before completion, it's cancelled without warning.

### Track tasks with done callback

```python
_pending: set[asyncio.Task[object]] = set()

def schedule_background_work(coro: Coroutine) -> asyncio.Task:
    task = asyncio.create_task(coro)
    _pending.add(task)
    task.add_done_callback(_pending.discard)
    return task

def _task_done(task: asyncio.Task) -> None:
    """Log exceptions from fire-and-forget tasks."""
    _pending.discard(task)
    if not task.cancelled() and (exc := task.exception()):
        logger.error("background_task_failed", error=str(exc), task=task.get_name())
```

### Prefer TaskGroup when possible

If you can await the results, use `TaskGroup` instead of manual task management:

```python
# Prefer this — structured, exceptions propagate
async with asyncio.TaskGroup() as tg:
    tg.create_task(send_notification())
    tg.create_task(update_analytics())

# Over this — unstructured, exceptions may be lost
asyncio.create_task(send_notification())
asyncio.create_task(update_analytics())
```

### When fire-and-forget is legitimate

Some operations are genuinely fire-and-forget — a message deletion that we don't care if it fails, a non-critical notification. In these cases, handle errors inside the task:

```python
async def schedule_delete(message: Message, delay: float = 5.0) -> None:
    """Delete a message after a delay. Errors are intentionally suppressed."""
    await asyncio.sleep(delay)
    with contextlib.suppress(TelegramBadRequest, TelegramNotFound):
        await message.delete()

# Tracked so GC doesn't cancel it
task = asyncio.create_task(schedule_delete(msg))
_pending.add(task)
task.add_done_callback(_pending.discard)
```

## Timeout Patterns

### asyncio.timeout() — context manager (preferred)

```python
async def fetch_with_timeout(url: str) -> dict:
    try:
        async with asyncio.timeout(10):
            return await client.get(url)
    except TimeoutError:
        raise InfraError(f"Request to {url} timed out after 10s")
```

Why not `asyncio.wait_for()`: `timeout()` is a context manager — composable, re-schedulable, can wrap multiple operations. `wait_for()` wraps a single coroutine and has edge cases with cancellation.

### Nested timeouts

```python
async def process_batch(contacts: list[Contact]) -> None:
    try:
        async with asyncio.timeout(300):  # 5 min total budget
            for contact in contacts:
                try:
                    async with asyncio.timeout(30):  # 30s per contact
                        await process_one(contact)
                except TimeoutError:
                    logger.warning("contact_timeout", contact_id=contact.id)
                    continue
    except TimeoutError:
        logger.error("batch_timeout", processed=count)
```

## Background Task Error Handling

Background tasks (pollers, workers) run outside request middleware scope. They need their own error handling:

```python
async def poll_call_history(contact_id: int) -> CallResult | None:
    """Background poller with per-iteration error handling."""
    deadline = asyncio.get_event_loop().time() + MAX_POLL_DURATION

    while asyncio.get_event_loop().time() < deadline:
        try:
            result = await call_history_api.get(contact_id)
        except (httpx.HTTPError, ConnectionError) as e:
            # Transient error — log, continue polling
            logger.warning("poll_error", contact_id=contact_id, error=str(e))
            await asyncio.sleep(POLL_INTERVAL)
            continue
        except asyncio.CancelledError:
            # Task cancelled (shutdown or user action) — clean exit
            logger.info("poll_cancelled", contact_id=contact_id)
            raise

        if is_final(result):
            return result
        await asyncio.sleep(POLL_INTERVAL)

    # Timeout — no result within budget
    logger.warning("poll_timeout", contact_id=contact_id)
    return None
```

Key pattern: catch transient errors with `continue` (keep polling), always re-raise `CancelledError`, have a timeout budget to prevent infinite polling.
