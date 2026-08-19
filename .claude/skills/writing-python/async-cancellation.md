# Cancellation and CancelledError

## CancelledError is BaseException

Since Python 3.8, `CancelledError` inherits from `BaseException`, not `Exception`. Bare `except Exception` does **not** catch it — this is intentional.

```python
# ✅ Correct: specific exception, re-raise after cleanup
async def worker():
    try:
        await long_operation()
    except asyncio.CancelledError:
        await release_resources()
        raise  # ALWAYS re-raise

# ❌ Wrong: swallows cancellation
async def bad_worker():
    try:
        await long_operation()
    except asyncio.CancelledError:
        pass  # breaks TaskGroup and asyncio.timeout()

# ❌ Wrong: bare except catches CancelledError
async def also_bad():
    try:
        await long_operation()
    except:  # catches CancelledError + KeyboardInterrupt
        pass
```

## Shield — Protect Critical Operations

```python
async def save_with_shield(data):
    try:
        result = await asyncio.shield(db.save(data))
        return result
    except asyncio.CancelledError:
        # db.save() is still running — shield protected it
        # but WE were cancelled
        raise  # propagate cancellation
```

**Gotchas:**
- `shield()` only protects the inner coroutine from **outer** cancellation
- The outer `await` still raises `CancelledError`
- Inside `asyncio.timeout()` or `wait_for()`, `shield()` creates orphaned tasks — the timeout cancels the outer await, but the shielded inner task runs without anyone awaiting it
- `shield()` does NOT help during event loop shutdown — `loop.close()` cancels everything
- Inside a `TaskGroup`, `shield()` lets a task escape structured concurrency — the shielded task outlives the group's scope

## Cleanup Pattern

```python
async def managed_connection():
    conn = await create_connection()
    try:
        await use_connection(conn)
    except asyncio.CancelledError:
        # Cleanup MUST be synchronous or very fast async
        # Don't start new long-running operations here
        await conn.close()  # short, deterministic
        raise
    finally:
        # finally also works, but be careful with async in finally
        if not conn.is_closed:
            await conn.close()
```

## Cancellation Counter (3.11+)

Tasks track pending cancellation count. `uncancel()` decrements it — used internally by `TaskGroup` and `asyncio.timeout()`.

```python
task = asyncio.current_task()
print(task.cancelling())  # number of pending cancel requests
# Only call task.uncancel() if you truly need to suppress one level
```

**Rule:** Never call `uncancel()` in application code. It's for framework internals.
