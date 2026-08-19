# Context Propagation with contextvars

## Middleware Pattern (aiogram)

```python
import uuid
import structlog
from structlog.contextvars import bind_contextvars, clear_contextvars, unbind_contextvars
from aiogram import BaseMiddleware

log = structlog.get_logger(__name__)


class RequestContextMiddleware(BaseMiddleware):
    """Bind request context for all downstream log calls."""

    async def __call__(self, handler, event, data):
        clear_contextvars()  # clear stale context from previous request
        bind_contextvars(
            request_id=str(uuid.uuid4())[:8],
            user_id=getattr(getattr(event, "from_user", None), "id", None),
            update_type=event.__class__.__name__,
        )
        log.info("request_started")
        try:
            result = await handler(event, data)
            log.info("request_completed")
            return result
        except Exception:
            log.exception("request_failed")
            raise
        finally:
            unbind_contextvars("request_id", "user_id", "update_type")
```

## Scoped Context (bound_contextvars)

For temporary context within a function — automatically cleaned up:

```python
from structlog.contextvars import bound_contextvars

async def process_deal(deal_id: int) -> None:
    with bound_contextvars(deal_id=deal_id):
        log.info("deal_processing_started")
        await validate_deal(deal_id)
        await update_status(deal_id)
        log.info("deal_processing_completed")
    # deal_id is removed from context here
```

## asyncio Task Propagation

`contextvars` automatically propagates to child tasks (shallow copy):

```python
import asyncio
from structlog.contextvars import bind_contextvars

bind_contextvars(request_id="abc-123")

async def child_task():
    # Has request_id="abc-123" (copied from parent)
    log.info("child_working")  # output includes request_id

# Child inherits context automatically
task = asyncio.create_task(child_task())
```

## Thread Context Passing

Since Python 3.9, `asyncio.to_thread()` automatically propagates the current `contextvars.Context` into the worker thread, so structlog contextvars set via `bind_contextvars()` are available in the thread with no manual passing:

```python
async def process_with_thread():
    def sync_work():
        log.info("working_in_thread")  # already has request_id etc.

    await asyncio.to_thread(sync_work)
```

**Note:** if you use a raw `ThreadPoolExecutor` instead of `asyncio.to_thread()`, context is NOT propagated automatically — you need the manual `get_contextvars()` / `bind_contextvars()` approach for that case.

## When to Use What

| API | Scope | Cleanup | Use case |
|-----|-------|---------|----------|
| `bind_contextvars()` | Until explicit unbind | Manual `unbind_contextvars()` | Middleware: request-wide context |
| `bound_contextvars()` | Context manager block | Automatic on exit | Function: temporary sub-operation |
| `clear_contextvars()` | Clears all | N/A | Start of request: clean slate |
| `get_contextvars()` | Returns current dict | N/A | Snapshot for passing to threads |
| `log.bind(k=v)` | That logger instance | N/A | Call-site: retry attempt, loop index |
