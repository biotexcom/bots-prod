# Error Handling Patterns (Python 3.14)

## Contents

- [When to Read References](#when-to-read-references)
- [Core Principles](#core-principles)
- [Handler Error Matrix](#handler-error-matrix)
- [Common Anti-Patterns](#common-anti-patterns)

Patterns for building resilient Python applications that fail predictably, recover gracefully, and provide clear debugging context.

## When to Read References

This file covers core patterns and decision-making. For deeper dives:

- **errors-exception-hierarchy.md** — designing hierarchies, UserError vs InfraError, handler error matrix, error messages
- **errors-retry.md** — stamina patterns, circuit breaker concepts, graceful degradation, fallback chains
- **errors-async.md** — ExceptionGroup, except*, TaskGroup error handling, CancelledError, fire-and-forget safety

## Core Principles

### 1. Exception type is the error code

Callers use `except SpecificError` to branch — the exception class itself serves as the error code. A `message: str` attribute provides human-readable context. Add a `details: dict` only when callers need structured data for logging or API responses.

```python
class BaseAppError(Exception):
    """Base for all application errors."""
    def __init__(self, message: str, *, details: dict[str, object] | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.details = details or {}

class UserError(BaseAppError):
    """User mistake — reply to user, return. No alert needed."""

class InfraError(BaseAppError):
    """Infrastructure down — reply to user, log for alert, may re-raise."""
```

Why this split matters: UserError means "tell the user and move on" — no Sentry alert, no re-raise. InfraError means "something external broke" — log it (Sentry captures), possibly re-raise for middleware. Bugs (`TypeError`, `KeyError`) are never caught — they propagate to the error middleware automatically.

### 2. Exception chaining — always explicit

Four patterns exist. Default to `from e`:

```python
# 1. Bare re-raise — preserves original traceback
except ConnectionError:
    logger.error("db_unavailable", host=host)
    raise

# 2. Wrap with cause — DEFAULT CHOICE
#    Caller sees your error, debugger sees the original
except httpx.HTTPStatusError as e:
    raise UnitalkError(f"API returned {e.response.status_code}") from e

# 3. Suppress original — hide library internals from API consumers
except SomeLibraryInternalError:
    raise PublicApiError("operation failed") from None

# 4. Implicit chain (no 'from') — AVOID
#    Sets __context__ but not __cause__. Confusing in tracebacks.
except SomeError:
    raise DifferentError("bad")  # Don't do this — use 'from e' or 'from None'
```

### 3. Log OR raise, not both

Logging an error and re-raising creates duplicate entries up the call stack. Each layer that catches and logs adds another copy.

```python
# WRONG — duplicates if caller also logs
except ConnectionError as e:
    logger.exception("connection failed")  # log here...
    raise  # ...and the caller logs it again

# RIGHT — raise with context, let the handler log once
except ConnectionError as e:
    raise InfraError("db connection failed") from e

# RIGHT — you ARE the final handler, log and don't re-raise
except InfraError:
    logger.exception("infra_error")
    await message.answer("Service temporarily unavailable")
    return
```

The rule: the code that **handles** the error (decides what to do about it) is the code that logs. Everyone else just raises.

### 4. Try block scope — minimal

The try block should contain **only** the operation that can raise the expected exception. Every extra line is by-catch risk — a `KeyError` from `prepare_query()` gets silently caught by an `except KeyError` meant for a dict lookup.

```python
# BAD — prepare_data() or process() could raise KeyError from a bug
try:
    data = prepare_data(raw)
    result = api.fetch(data)
    output = process(result)
except (KeyError, ConnectionError):
    output = default

# GOOD — only the external call is in try
data = prepare_data(raw)
try:
    result = api.fetch(data)
except ConnectionError:
    output = default
else:
    output = process(result)
```

For the full scope-narrowing methodology (checklist, common patterns, when try/except vs conditional check), see the `try-except` skill.

### 5. Fail fast — validate at the top

Check inputs before doing any work. Guard clauses keep code flat and make errors obvious:

```python
async def import_contacts(file: BufferedReader, manager_id: int) -> ImportResult:
    if not file.name.endswith(".csv"):
        raise ImportValidationError("Expected .csv file")
    rows = parse_csv(file)
    if not rows:
        raise ImportValidationError("CSV file is empty")
    # ... actual work starts here
```

Validation placement:
- **Pydantic** — structure and format at system boundaries (API payloads, config)
- **Service layer** — business rules (balance >= amount, user has permission)
- **DB constraints** — data integrity (unique, FK, check constraints)

### 6. Retry with stamina — not hand-rolled

Every external I/O call needs retry. Use `stamina` — it handles backoff, jitter, timeout, async, and instrumentation automatically.

```python
import stamina

# Decorator — most common
@stamina.retry(on=httpx.HTTPError, attempts=3, timeout=10)
async def fetch_call_history(phone: str) -> list[HistoryCallEntry]:
    ...

# Conditional retry — e.g. only retry 5xx, not 4xx
@stamina.retry(on=lambda e: isinstance(e, httpx.HTTPStatusError) and e.response.status_code >= 500)
async def call_external_api(payload: dict) -> dict:
    ...
```

For the full retry/resilience patterns (retry_context, circuit breaker, degradation chains), see `errors-retry.md`.

### 7. Async error safety

Three rules for async error handling:

1. **Never fire-and-forget** — bare `create_task()` loses exceptions silently. Track tasks in a `set` with `add_done_callback`, or use `TaskGroup`.

2. **Always re-raise CancelledError** — it's `BaseException`, not `Exception`. Cleanup then re-raise. Never swallow it.

3. **Use `except*` for TaskGroup errors** — `TaskGroup` raises `ExceptionGroup` on failure. Handle with `except*` syntax.

```python
# TaskGroup + except*
try:
    async with asyncio.TaskGroup() as tg:
        tg.create_task(sync_contacts())
        tg.create_task(sync_managers())
except* ConnectionError as eg:
    logger.error("sync_partial_failure", count=len(eg.exceptions))
except* ValueError as eg:
    logger.error("sync_validation_errors", errors=[str(e) for e in eg.exceptions])
```

For full async error patterns, see `errors-async.md`.

## Handler Error Matrix

Quick reference for handler-level error handling:

| Error type | Catch? | Reply to user? | Log? | Re-raise? |
|---|---|---|---|---|
| UserError | Yes | Yes (explain) | No | No — `return` |
| InfraError | Yes | Yes (generic) | `logger.error()` | Optional (middleware catches if re-raised) |
| Bug (TypeError, KeyError) | **No** | Middleware replies | Middleware `logger.exception()` | Propagates automatically |

```python
# Handler following the matrix
async def on_call(callback: CallbackQuery, service: FromDishka[CallInitiator]) -> None:
    try:
        await service.initiate_call(contact_id)
    except WrongPhoneError as e:
        # UserError — reply, return, no log
        await callback.answer(e.message, show_alert=True)
        return
    except UnitalkError as e:
        # InfraError — reply, log (Sentry captures), return
        await callback.answer("Service unavailable", show_alert=True)
        logger.error("call_initiation_failed", error=e.message)
        return
    # TypeError/KeyError? Not caught — middleware handles
```

## Common Anti-Patterns

| Anti-pattern | Problem | Fix |
|---|---|---|
| `except Exception: pass` | Swallows bugs silently | Catch specific types, or log + re-raise |
| `except Exception` in middle of logic | Hides every bug in the block | Catch only expected exceptions from external calls |
| `except KeyError` on dict | By-catch from nested calls | `dict.get()` or `if key in d` |
| `except AttributeError` on method call | By-catch from method internals | `hasattr()` or type check |
| Log and re-raise | Duplicate log entries | Log OR raise, not both |
| Hand-rolled retry with `time.sleep()` | No jitter, no async, no timeout | `@stamina.retry(on=...)` |
| Bare `create_task()` | Exceptions silently lost | Track in set + `add_done_callback` |
| `except CancelledError: pass` | Breaks shutdown, hangs forever | Cleanup then `raise` |
| `raise X` without `from e` | Lost traceback context | `raise X from e` |
| Defensive `return default` on error | Caller can't distinguish success from failure | Raise, let caller decide |
