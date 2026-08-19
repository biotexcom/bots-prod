# Structured Logging with structlog (26.x, Python 3.14)

## Contents

- [Quick Setup](#quick-setup)
- [Processor Chain](#processor-chain)
- [Context Propagation](#context-propagation)
- [What to Log](#what-to-log)
- [What NOT to Log](#what-not-to-log)
- [Exception Logging](#exception-logging)
- [Async Logging](#async-logging)
- [Custom Processors](#custom-processors)

## Quick Setup

```python
import structlog
log = structlog.get_logger(__name__)
```

One line per module. Configuration happens once at startup — see `logging-structlog-config.md`.

## Processor Chain

Processors run sequentially on every log event. Order matters for both correctness and performance.

```
merge_contextvars → filter_by_level → add_log_level → add_logger_name →
PositionalArgumentsFormatter → TimeStamper → StackInfoRenderer →
ExceptionRenderer → wrap_for_formatter
```

**Why this order:**
- `merge_contextvars` **first** — context won't propagate if it runs after other processors
- `filter_by_level` **early** — drops low-level events before expensive processors run (timestamps, stack inspection, exception rendering all skipped)
- `CallsiteParameterAdder` (if used) **last before renderer** — it inspects the call stack, which is comparatively expensive (the official docs advise adding only the callsite parameters you actually need)
- `wrap_for_formatter` **last** when using `ProcessorFormatter` — hands off to stdlib handler, not a renderer

The actual renderer (`ConsoleRenderer` or `JSONRenderer`) lives inside `ProcessorFormatter` in stdlib's `dictConfig`.

## Context Propagation

Use `contextvars` for request-scoped data. It propagates automatically across `await` boundaries and into `create_task()` children.

```python
from structlog.contextvars import bind_contextvars, clear_contextvars, unbind_contextvars

class LoggingMiddleware(BaseMiddleware):
    async def __call__(self, handler, event, data):
        clear_contextvars()
        bind_contextvars(
            user_id=event.from_user.id if hasattr(event, "from_user") else None,
            update_type=event.__class__.__name__,
        )
        try:
            return await handler(event, data)
        finally:
            unbind_contextvars("user_id", "update_type")
```

### Choosing the right binding scope

| Mechanism | Scope | Cleanup | Use case |
|-----------|-------|---------|----------|
| `bind_contextvars()` | Until explicit unbind | Manual `unbind_contextvars()` | Middleware: request-wide context |
| `bound_contextvars()` | Context manager block | Automatic on exit | Function: temporary sub-operation |
| `clear_contextvars()` | Clears all | N/A | Start of request: clean slate |
| `log.bind(k=v)` | That logger instance only | N/A | Call-site: retry attempt, loop index |

**Rule:** contextvars for request-wide, `.bind()` for call-site-specific.

For thread context passing and async task propagation details, see `logging-context-propagation.md`.

## What to Log

### Log at boundaries — not inside tight loops
```python
# Service entry
log.info("contact_created", contact_id=contact.id, manager_id=manager_id)

# External call result
log.info("telephony_call_initiated", call_id=call.id, duration_ms=elapsed)

# State transition
log.info("deal_status_changed", deal_id=deal.id, from_status="new", to_status="qualified")

# Aggregate instead of per-item
log.info("items_processed", count=len(items))  # not: log inside the loop
```

### Event naming
- snake_case verb phrases: `contact_created`, `payment_failed`, `export_started`
- Machine-readable, grep-friendly, no sentences

### Structured kwargs — never f-strings
```python
# Structured — searchable, filterable
log.info("order_created", order_id=order.id, amount=order.total)

# Destroys structure, can't filter by order_id
log.info(f"Order {order.id} created with amount {order.total}")
```

### Canonical Log Lines (Stripe pattern)
Bind context progressively throughout the request, emit one comprehensive log line at the end. Reduces volume while maximizing observability per event:

```python
async def __call__(self, handler, event, data):
    clear_contextvars()
    bind_contextvars(user_id=event.from_user.id)
    # ... handler runs, services add more context via bind_contextvars() ...
    # At the end: one rich log line with everything
    log.info("request_completed")  # includes user_id + everything bound downstream
```

## What NOT to Log

1. **PII** — no names, phones, emails. Use only IDs: `contact_id=42`
2. **Secrets** — no tokens, passwords, API keys
3. **Hot loop internals** — aggregate: `log.info("items_processed", count=len(items))`
4. **Log AND raise** — pick one. Log at the handling site; raise everywhere else
5. **Silent exception swallowing** — `except: pass` is forbidden; at minimum `log.exception()`

## Exception Logging

```python
# Unexpected errors — log.exception() includes full traceback automatically
try:
    await external_api.call()
except ExternalServiceError:
    log.exception("external_call_failed", service="telephony")
    # handle or re-raise, not both

# Expected errors you want traced — exc_info=True adds traceback to warning
try:
    result = await risky_operation()
except TransientError:
    log.warning("transient_error", exc_info=True, retry_in_sec=5)
```

## Async Logging

structlog provides async variants of all logging methods, prefixed with `a`:

```python
await log.ainfo("request_started", path=request.url.path)
await log.awarning("rate_limit_approaching", remaining=5)
await log.aexception("unexpected_error")
```

structlog's async methods (e.g. `stdlib.BoundLogger.ainfo`, added in 23.1.0) work by dispatching the sync call to `asyncio.get_running_loop().run_in_executor(None, ...)` — the default thread-pool executor. structlog's own performance docs warn that moving log processing into separate threads prevents your application from hanging but comes with a performance cost, and advise deciding judiciously whether that price is worth paying — if your processor chain has good, predictable performance with no external dependencies (as it should), it might not be. So for a normal, fast, non-blocking processor chain (the common case), async logging adds thread-pool dispatch overhead and is NOT the safer choice for high-throughput paths — prefer sync logging unless the chain has slow/blocking I/O.

## Custom Processors

A processor is any callable with signature `(logger, method_name, event_dict) -> event_dict`:

```python
def add_service_name(logger, method_name, event_dict):
    event_dict.setdefault("service", "call-bot")
    return event_dict
```

### Filtering with DropEvent
Raise `structlog.DropEvent` to silently discard a log event:

```python
import structlog

def drop_health_checks(logger, method_name, event_dict):
    if event_dict.get("event") == "request_completed" and event_dict.get("path") == "/health":
        raise structlog.DropEvent
    return event_dict
```

### Factory pattern (closure captures config)
```python
def make_drop_by_path(paths: frozenset[str]):
    def processor(logger, method_name, event_dict):
        if event_dict.get("path") in paths:
            raise structlog.DropEvent
        return event_dict
    return processor
```

Add custom processors to the chain in `structlog.configure(processors=[...])`.
