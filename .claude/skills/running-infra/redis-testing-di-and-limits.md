# Redis test DI overrides and test anti-patterns

## Contents

- [Dishka DI Test Override](#dishka-di-test-override)
- [Disabling Retry in Tests](#disabling-retry-in-tests)
- [Testing Error Handling](#testing-error-handling)
- [When to Use Real Redis](#when-to-use-real-redis)
- [Test Anti-Patterns](#test-anti-patterns)

## Dishka DI Test Override

```python
from dishka import Provider, Scope, provide
from fakeredis.aioredis import FakeRedis
from redis.asyncio import Redis

class TestRedisProvider(Provider):
    scope = Scope.APP

    @provide
    async def redis(self) -> AsyncIterable[Redis]:
        client = FakeRedis(decode_responses=True)
        yield client
        await client.aclose()
```

Replace `InfraProvider` with `TestRedisProvider` in test container setup.

## Disabling Retry in Tests

```python
# conftest.py (root)
import stamina

@pytest.fixture(autouse=True)
def _disable_retries():
    stamina.set_testing(True)
    yield
    stamina.set_testing(False)
```

Without this, every `@stamina.retry` decorator adds retry delays to tests — making them 3x slower.

## Testing Error Handling

```python
async def test_graceful_degradation_on_redis_failure():
    """Service returns fallback when Redis is down."""
    redis_mock = AsyncMock(spec=Redis)
    redis_mock.get.side_effect = ConnectionError("Connection refused")

    service = CacheService(redis_mock)
    result = await service.get_cached_user(42)

    assert result is None  # graceful fallback, not exception

async def test_retry_on_transient_error():
    """stamina retries on ConnectionError."""
    redis_mock = AsyncMock(spec=Redis)
    redis_mock.get.side_effect = [
        ConnectionError("transient"),
        "cached_value",
    ]
    # With stamina.set_testing(True), no actual retry happens
    # Test the error handling path directly instead
```

## When to Use Real Redis

fakeredis is sufficient for most tests. Use real Redis (Docker) when testing:

- Lua scripts with complex logic (fakeredis Lua has gaps)
- Connection pooling and reconnection behavior
- Pub/Sub timing under load
- Redis Streams consumer groups with multiple consumers
- Performance/load characteristics
- Less common commands not supported by fakeredis

### Real Redis in CI (GitHub Actions)

```yaml
jobs:
  test:
    runs-on: ubuntu-latest
    services:
      redis:
        image: redis:8-alpine
        ports:
          - 6379:6379
        options: >-
          --health-cmd "redis-cli ping"
          --health-interval 10s
          --health-timeout 5s
          --health-retries 5
    steps:
      - uses: actions/checkout@v7
      - name: Run tests
        env:
          REDIS_URL: redis://localhost:6379/1
        run: pytest tests/
```

## Test Anti-Patterns

1. **Shared state between tests** — not using fresh FakeRedis instances or FLUSHDB. One test sets a key, another reads it unexpectedly
2. **`time.sleep()` for TTL** — makes tests slow and flaky. Check TTL value instead
3. **decode_responses mismatch** — production uses `True` but tests use default `False`. Assertions fail comparing `b"value"` vs `"value"`
4. **Over-mocking Redis** — `AsyncMock(spec=Redis)` for everything misses real Redis behavior bugs. Use FakeRedis for actual command execution
5. **Pub/Sub channel collisions** — parallel tests publishing to same channel name. Use `f"test:{uuid4()}"` for unique channels
6. **No retry disabling** — stamina retries add delays. Always `stamina.set_testing(True)` in conftest
7. **Session-scoped async fixtures** — FakeAsyncRedis in session scope can outlive the event loop. Use function scope for async Redis fixtures
