# Pipeline errors, graceful degradation, circuit breakers and pool exhaustion

## Contents

- [Pipeline Error Handling](#pipeline-error-handling)
- [Graceful Degradation](#graceful-degradation)
- [Circuit Breaker Pattern](#circuit-breaker-pattern)
- [Connection Pool Exhaustion](#connection-pool-exhaustion)

## Pipeline Error Handling

### Non-transactional pipeline (partial failures)

Each command executes independently. Failed commands return exception objects in results:

```python
pipe = r.pipeline(transaction=False)
pipe.set("key1", "value1")
pipe.incr("key1")  # WRONGTYPE error
pipe.set("key2", "value2")
results = await pipe.execute(raise_on_error=False)
# results = [True, ResponseError('WRONGTYPE...'), True]
# key1 was set, key2 was set, incr failed independently
```

With `raise_on_error=True` (default): raises the first error, but all commands were still executed on the server.

### Transactional pipeline (MULTI/EXEC)

**Not a rollback mechanism** — it's atomic execution, not atomic success:

```python
pipe = r.pipeline(transaction=True)
pipe.set("mystr", "hello")
pipe.incr("mystr")  # runtime error: not an integer
pipe.set("other", "world")
results = await pipe.execute(raise_on_error=False)
# results = [True, ResponseError('WRONGTYPE...'), True]
# "mystr" = "hello", "other" = "world" — both SET succeeded
# incr failed but did NOT roll back the SETs
```

Two failure points:
- **Queue-time errors**: command syntax error before EXEC → `ExecAbortError`, NO commands execute
- **Runtime errors**: all commands execute, errors appear at their position in results

### WATCH + optimistic locking

```python
async def transfer(r: Redis, src: str, dst: str, amount: int) -> None:
    async def _do(pipe: Pipeline) -> None:
        src_bal = int(await pipe.get(src) or 0)
        dst_bal = int(await pipe.get(dst) or 0)
        pipe.multi()
        pipe.set(src, src_bal - amount)
        pipe.set(dst, dst_bal + amount)
    await r.transaction(_do, src, dst)  # auto-retries on WatchError
```

## Graceful Degradation

### Cache reads — return None on failure

```python
async def get_cached(self, key: str) -> str | None:
    try:
        return await self._redis.get(key)
    except (ConnectionError, TimeoutError, OSError):
        log.warning("redis_cache_fallback", key=key)
        return None  # caller falls through to DB
```

### Non-critical operations — silently skip

```python
async def increment_counter(self, key: str) -> None:
    try:
        await self._redis.incr(key)
    except (ConnectionError, TimeoutError, OSError):
        log.warning("redis_counter_skip", key=key)
```

### Critical writes — queue for later

```python
_pending_writes: list[tuple[str, str]] = []

async def reliable_set(self, key: str, value: str) -> None:
    try:
        await self._redis.set(key, value)
    except (ConnectionError, TimeoutError, OSError):
        _pending_writes.append((key, value))
        log.warning("redis_write_queued", key=key, queue_size=len(_pending_writes))
```

### FSM state (aiogram) — accept the failure

FSM state is critical but short-lived. If Redis is down:
- User gets an error, re-sends /start
- Redis downtime is usually brief (seconds)
- In-memory fallback risks inconsistency when Redis returns

Simplest approach: log the error, let the user retry.

## Circuit Breaker Pattern

Track consecutive failures; fast-fail when Redis is persistently down:

```python
import time

class RedisCircuitBreaker:
    __slots__ = ("_threshold", "_timeout", "_failures", "_last_fail", "_state")

    def __init__(self, threshold: int = 5, timeout: float = 30.0) -> None:
        self._threshold = threshold
        self._timeout = timeout
        self._failures = 0
        self._last_fail = 0.0
        self._state = "closed"  # closed | open | half_open

    def record_success(self) -> None:
        self._failures = 0
        self._state = "closed"

    def record_failure(self) -> None:
        self._failures += 1
        self._last_fail = time.monotonic()
        if self._failures >= self._threshold:
            self._state = "open"

    def allow_request(self) -> bool:
        if self._state == "closed":
            return True
        if self._state == "open":
            if time.monotonic() - self._last_fail >= self._timeout:
                self._state = "half_open"
                return True
            return False
        return True  # half_open: allow probe
```

Trip on: `ConnectionError`, `TimeoutError`. NOT on `ResponseError` or `DataError` (those are application bugs).

## Connection Pool Exhaustion

### Two pool types

| Pool | On exhaustion | Behavior |
|------|--------------|----------|
| `ConnectionPool` (default) | `MaxConnectionsError` immediately | Non-blocking, default `max_connections=2³¹` |
| `BlockingConnectionPool` | Waits up to `timeout` seconds | Blocking, default `max_connections=50`, `timeout=20` |

### Prevention

```python
pool = redis.BlockingConnectionPool(
    max_connections=20,
    timeout=5,  # fail fast if exhausted
)
r = redis.Redis(connection_pool=pool)
```

### Common causes
- Not closing connections (`await r.aclose()`)
- Long-running blocking commands (BLPOP, SUBSCRIBE)
- PubSub connections not closed
- Connection leaks in error paths (exception before release)
