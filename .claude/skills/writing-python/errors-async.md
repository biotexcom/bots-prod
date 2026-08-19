# Async Error Handling (Python 3.14)

## Contents

- [ExceptionGroup and except*](#exceptiongroup-and-except)
- [TaskGroup Error Handling](#taskgroup-error-handling)

## ExceptionGroup and except*

Python 3.11+ introduced `ExceptionGroup` for bundling multiple independent exceptions, and `except*` for selectively handling them. This is primarily relevant when using `TaskGroup` for structured concurrency.

### Basic except* syntax

```python
try:
    async with asyncio.TaskGroup() as tg:
        tg.create_task(task_a())
        tg.create_task(task_b())
        tg.create_task(task_c())
except* ValueError as eg:
    # eg is an ExceptionGroup containing only the ValueError instances
    for e in eg.exceptions:
        logger.error("validation_error", error=str(e))
except* ConnectionError as eg:
    # Separate handler for connection errors
    logger.error("connection_errors", count=len(eg.exceptions))
```

Key behavior:
- Each `except*` clause receives a **subgroup** — an ExceptionGroup containing only exceptions matching that type
- Multiple `except*` clauses can each handle different exception types from the same group
- Unlike regular `except`, `except*` clauses are **not mutually exclusive** — if the group contains both `ValueError` and `ConnectionError`, both handlers run
- Unhandled exception types in the group **propagate** — they are not silenced

### ExceptionGroup vs BaseExceptionGroup

- `ExceptionGroup` extends `Exception` — wraps only `Exception` subclasses
- `BaseExceptionGroup` extends `BaseException` — the base-level group type for non-`Exception` failures
- `TaskGroup` raises `ExceptionGroup` for regular exceptions; a `BaseExceptionGroup` appears only for `BaseException` subclasses OTHER than the special-cased ones — a task's `CancelledError` is excluded from the group entirely, and `KeyboardInterrupt` / `SystemExit` are re-raised directly, never wrapped in any group (docs.python.org asyncio-task)

### contextlib.suppress and ExceptionGroup

`contextlib.suppress()` was fixed in Python 3.12.0 to suppress a matching exception raised as part of a `BaseExceptionGroup` (docs.python.org: "Changed in version 3.12: suppress now supports suppressing exceptions raised as part of a BaseExceptionGroup"). Since this skill targets Python 3.14, `contextlib.suppress` correctly suppresses the matching exception out of the group:

```python
# This works correctly on Python 3.12+
with contextlib.suppress(ValueError):
    async with asyncio.TaskGroup() as tg:
        tg.create_task(might_raise_value_error())
# ValueError is suppressed; only unrelated exceptions in the group propagate

# except* remains the right choice when you need to inspect/log the exceptions
try:
    async with asyncio.TaskGroup() as tg:
        tg.create_task(might_raise_value_error())
except* ValueError:
    pass  # Now it's suppressed
```

## TaskGroup Error Handling

### What happens when a task fails

1. The failing task's exception is captured
2. All other tasks in the group are **cancelled**
3. TaskGroup waits for all tasks to finish (handle their cancellation)
4. An `ExceptionGroup` containing all task exceptions is raised

```python
async def fetch_all_data() -> tuple[list[User], list[Order]]:
    """Fetch users and orders concurrently. Both must succeed."""
    try:
        async with asyncio.TaskGroup() as tg:
            users_task = tg.create_task(fetch_users())
            orders_task = tg.create_task(fetch_orders())
    except* httpx.HTTPError as eg:
        logger.error("fetch_failed", errors=[str(e) for e in eg.exceptions])
        raise InfraError("Data fetch failed") from eg

    return users_task.result(), orders_task.result()
```

### Partial success pattern

When some tasks can fail while others succeed, and you want to keep the successes:

```python
async def sync_contacts(contacts: list[Contact]) -> SyncResult:
    """Sync contacts, collecting successes and failures separately."""
    succeeded: list[int] = []
    failed: list[tuple[int, str]] = []

    async with asyncio.TaskGroup() as tg:
        tasks = {
            contact.id: tg.create_task(sync_one(contact))
            for contact in contacts
        }

    # This approach won't work — TaskGroup cancels all on first error.
    # Instead, make each task handle its own errors:

async def sync_one_safe(contact: Contact) -> tuple[int, str | None]:
    """Wrapper that catches errors per-task instead of failing the group."""
    try:
        await api.sync(contact)
        return contact.id, None
    except httpx.HTTPError as e:
        return contact.id, str(e)

async def sync_contacts(contacts: list[Contact]) -> SyncResult:
    async with asyncio.TaskGroup() as tg:
        tasks = [tg.create_task(sync_one_safe(c)) for c in contacts]
    results = [t.result() for t in tasks]
    succeeded = [cid for cid, err in results if err is None]
    failed = [(cid, err) for cid, err in results if err is not None]
    return SyncResult(succeeded=succeeded, failed=failed)
```

The pattern: when you need partial success, handle errors **inside** each task so the TaskGroup sees all tasks as successful. When you need all-or-nothing, let exceptions propagate and the TaskGroup cancels siblings.
