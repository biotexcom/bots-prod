# Retry and Resilience Patterns

## Contents

- [stamina Retry Patterns](#stamina-retry-patterns)
- [Choosing What to Retry](#choosing-what-to-retry)

## stamina Retry Patterns

`stamina` is an opinionated wrapper around `tenacity` that does the right thing by default: exponential backoff with jitter, configurable limits, automatic async support, and auto-instrumentation (structlog + Prometheus).

### Decorator — most common pattern

```python
import stamina
import httpx

@stamina.retry(on=httpx.HTTPError, attempts=3, timeout=10)
async def fetch_data(url: str) -> dict:
    async with httpx.AsyncClient() as client:
        resp = await client.get(url)
        resp.raise_for_status()
        return resp.json()
```

Key parameters:
- `on` — exception type(s) to retry on. **Required.** Never retry on bare `Exception`.
- `attempts` — max retry count (default: 10)
- `timeout` — total time budget in seconds (default: 45s). Accepts `int`, `float`, or `timedelta`.
- `wait_initial` — first backoff delay (default: 0.1s)
- `wait_max` — backoff ceiling (default: 5s)
- `wait_jitter` — random jitter added to each delay (default: 1s)

### Conditional retry — callable `on` parameter

Retry only on specific conditions (e.g., 5xx but not 4xx):

```python
def _retry_on_server_error(exc: Exception) -> bool:
    if isinstance(exc, httpx.HTTPStatusError):
        return exc.response.status_code >= 500
    return isinstance(exc, httpx.ConnectError | httpx.TimeoutException)

@stamina.retry(on=_retry_on_server_error, attempts=3)
async def call_api(payload: dict) -> dict:
    ...
```

The callable receives the exception and returns `bool` (retry or not), or `float`/`timedelta` (custom delay — useful for `Retry-After` headers).

### Block-level retry — retry_context

When you need to retry a specific section, not the whole function:

```python
async def process_batch(contacts: list[Contact]) -> None:
    for contact in contacts:
        async for attempt in stamina.retry_context(on=httpx.HTTPError, attempts=3):
            with attempt:
                await api.update_contact(contact)
```

### RetryingCaller — for one-off calls

```python
rc = stamina.AsyncRetryingCaller(attempts=5)
result = await rc(httpx.HTTPError, fetch_data, url)

# Or pre-bind the exception type:
bound = rc.on(httpx.HTTPError)
result = await bound(fetch_data, url)
```

Use `AsyncRetryingCaller` for async callables — it has no `.acall()` method; call the instance directly (`__call__`). `RetryingCaller` is the sync counterpart for sync callables.

### Per-category retry configuration

Different external systems deserve different retry configs:

```python
# Supabase repos — transient connection errors
@stamina.retry(on=(httpx.ConnectError, httpx.TimeoutException), attempts=3, timeout=10)
async def get_contacts(self, batch_size: int) -> list[Contact]: ...

# Redis state — fast, short timeout
@stamina.retry(on=(ConnectionError, TimeoutError), attempts=3, timeout=5)
async def store_result(self, key: str, data: dict) -> None: ...

# External API — longer timeout, conditional retry
@stamina.retry(on=_retry_on_server_error, attempts=3, timeout=30)
async def direct_call(self, sip: str, phone: str) -> None: ...
```

## Choosing What to Retry

### Retry-safe operations

Only retry operations that are **idempotent** or where duplicate execution is harmless:

| Safe to retry | NOT safe to retry |
|---|---|
| GET requests | POST that creates a resource (without idempotency key) |
| Database SELECT | INSERT without ON CONFLICT |
| Cache reads | Payment charges |
| Idempotent PUT/DELETE | Email/SMS sends |
| Operations with idempotency keys | State mutations without locks |

### Exception types to retry

Be specific about what exceptions mean retry-worthy failures:

```python
# GOOD — specific transient errors
@stamina.retry(on=(httpx.ConnectError, httpx.TimeoutException))

# GOOD — tuple of known transient types
@stamina.retry(on=(ConnectionError, TimeoutError, OSError))

# BAD — retries bugs, validation errors, everything
@stamina.retry(on=Exception)

# BAD — retries on "not found" (won't help)
@stamina.retry(on=httpx.HTTPStatusError)  # includes 404, 422, etc.
```
