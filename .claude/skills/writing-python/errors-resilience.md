# Circuit breakers, graceful degradation and testing retries

## Contents

- [Circuit Breaker Concepts](#circuit-breaker-concepts)
- [Graceful Degradation](#graceful-degradation)
- [Testing Retry Logic](#testing-retry-logic)

## Circuit Breaker Concepts

A circuit breaker prevents cascading failures by stopping requests to a failing service after repeated failures:

```
CLOSED (normal) → failures exceed threshold → OPEN (reject all)
OPEN → timeout expires → HALF-OPEN (allow one test request)
HALF-OPEN → test succeeds → CLOSED
HALF-OPEN → test fails → OPEN
```

In practice, circuit breakers are rarely implemented by hand in Python applications. For most services, stamina retry with appropriate timeout is sufficient. Consider a circuit breaker library when:

- You have multiple consumers of the same external service
- The external service has known recovery patterns (minutes, not seconds)
- You need to fail fast instead of waiting for timeout on every request

The `circuitbreaker` library provides a decorator-based implementation:

```python
from circuitbreaker import circuit

@circuit(failure_threshold=5, recovery_timeout=60)
async def call_external_api(payload: dict) -> dict:
    ...
```

For most backend services, stamina retry handles the common case well enough. Don't add circuit breaker complexity unless you have evidence of cascading timeout failures.

## Graceful Degradation

When a primary source fails, fall back to an alternative. The key rule: **catch specific infra errors, never bare `Exception`** — broad catches hide bugs.

### Single fallback

```python
async def get_contact_name(contact_id: int) -> str:
    try:
        contact = await repo.get_by_id(contact_id)
    except (httpx.ConnectError, httpx.TimeoutException):
        logger.warning("db_fallback", contact_id=contact_id)
        return f"Contact #{contact_id}"
    return contact.full_name
```

### Fallback chain

```python
async def get_exchange_rate(currency: str) -> Decimal:
    """Try primary API, then backup API, then cached rate."""
    for provider, fetcher in [
        ("primary", primary_api.get_rate),
        ("backup", backup_api.get_rate),
        ("cache", cache.get_rate),
    ]:
        try:
            return await fetcher(currency)
        except (httpx.HTTPError, ConnectionError, TimeoutError):
            logger.warning("rate_provider_failed", provider=provider, currency=currency)
            continue
    raise InfraError(f"All rate providers failed for {currency}")
```

### Degradation vs. hiding failures

Good degradation is **visible** — it logs a warning, possibly serves stale data or a reduced feature set, and the caller knows something is degraded. Bad degradation silently returns a default, and nobody knows the system is broken.

```python
# BAD — silent degradation, masks failure
async def get_user_settings(user_id: int) -> Settings:
    try:
        return await settings_repo.get(user_id)
    except Exception:
        return Settings()  # Caller never knows settings are defaults

# GOOD — visible degradation with logging
async def get_user_settings(user_id: int) -> Settings:
    try:
        return await settings_repo.get(user_id)
    except (httpx.ConnectError, httpx.TimeoutException):
        logger.warning("settings_fallback_to_default", user_id=user_id)
        return Settings()
```

## Testing Retry Logic

### Disable retries globally in tests

```python
# conftest.py
import stamina

@pytest.fixture(autouse=True)
def _disable_retries():
    stamina.set_active(False)
```

This makes all `@stamina.retry` decorators pass through without delay or retry — tests run fast and deterministically.

### Test that retry is configured

Don't test the retry mechanism itself (stamina is well-tested). Test that your code configures retry correctly by checking that transient errors are retried and permanent errors are not:

```python
async def test_transient_error_retries(mock_client: AsyncMock) -> None:
    """Verify transient errors trigger retry by checking call count."""
    stamina.set_active(True)  # Re-enable retry for this test — set_active(False) from the
    # autouse fixture above wins over the testing flag: the retry decorator checks
    # CONFIG.is_active first and, when inactive, never consults the testing config, so
    # stamina.set_testing(testing=False) would leave call_count == 1 and fail this test.
    mock_client.get.side_effect = [httpx.ConnectError("down"), mock_response(200)]

    result = await fetch_data("https://example.com")

    assert mock_client.get.call_count == 2
    assert result == expected_data
```

### Test fallback behavior

```python
async def test_graceful_degradation(mock_repo: AsyncMock) -> None:
    mock_repo.get_by_id.side_effect = httpx.ConnectError("db down")

    name = await get_contact_name(contact_id=42)

    assert name == "Contact #42"  # Fallback value
```
