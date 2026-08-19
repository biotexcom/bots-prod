# Redis operational practices, gotchas and the reference files

## Contents

- [MEDIUM](#medium)
- [Common Gotchas](#common-gotchas)
- [Reference Files](#reference-files)

## MEDIUM

### 12. Lua scripting for atomic multi-step operations

When you need to read-then-write atomically (and WATCH/MULTI is too complex), use Lua. Scripts block ALL other Redis operations while running (single-threaded) — keep them fast (<1ms for hot paths).

```python
# Define as module-level constant (parameterized — one cached script for all keys)
_ADJUST_BALANCE = """
local current = tonumber(redis.call('GET', KEYS[1]) or '0')
local delta = tonumber(ARGV[1])
if current + delta < 0 then
    return redis.error_reply('ERR insufficient balance')
end
return redis.call('INCRBY', KEYS[1], delta)
"""

# Register once in __init__ or DI provider
class BalanceStore:
    __slots__ = ("_redis", "_script")

    def __init__(self, r: redis.Redis) -> None:
        self._redis = r
        self._script = r.register_script(_ADJUST_BALANCE)

    @stamina.retry(on=(ConnectionError, TimeoutError, OSError), attempts=3, timeout=5)
    async def adjust(self, user_id: int, amount: int) -> int:
        return await self._script(keys=[f"balance:{user_id}"], args=[amount])
```

`register_script()` uses EVALSHA with automatic fallback to SCRIPT LOAD — handles script cache eviction transparently.

**Key rules:**
- All keys accessed MUST be in the `keys` list (Cluster compatibility)
- Never generate scripts dynamically (`f"... '{key}' ..."`) — fills script cache, use KEYS/ARGV
- `redis.call()` for fast-fail; `redis.pcall()` to handle errors within the script
- Lua numbers → Redis integers (truncated). Return floats as strings: `tostring(3.14)`

Full patterns (rate limiting, compare-and-swap, bulk ops, testing) → `redis-lua-scripting.md`

### 13. Memory management

Recommended eviction policy: **`allkeys-lru`** — evicts least recently used keys across all keys. Works well for cache-heavy workloads.

| Policy | Scope | Best For |
|--------|-------|----------|
| `allkeys-lru` | All keys | General-purpose caching (recommended default) |
| `volatile-lru` | Keys with TTL | Mix of persistent + cache keys |
| `noeviction` | None | Data that must never be lost |
| `allkeys-lfu` | All keys | Stable frequency patterns |

Small structures use listpack encoding (compact array) — up to 10x less memory. Exceeding thresholds auto-converts to standard encoding:
- `hash-max-listpack-entries 512` (fields before hashtable)
- `hash-max-listpack-value 64` (max bytes per field value)

→ `redis-data-structures.md` for memory optimization details

### 14. Docker deployment

```yaml
redis:
  image: redis:8-alpine
  volumes:
    - redis-data:/data
  command: >
    redis-server
    --appendonly yes
    --appendfsync everysec
    --aof-use-rdb-preamble yes
    --maxmemory 256mb
    --maxmemory-policy allkeys-lru
    --tcp-keepalive 300
  healthcheck:
    test: ["CMD", "redis-cli", "ping"]
    interval: 10s
    timeout: 5s
    retries: 5
    start_period: 10s
  deploy:
    resources:
      limits:
        memory: 512M
```

Key points: named volume at `/data`, `maxmemory` less than container memory limit (leave room for fork/rewrite), `tcp-keepalive 300` to detect dead connections.

→ `redis-docker.md`

### 15. Testing with fakeredis

```python
from fakeredis.aioredis import FakeRedis

@pytest.fixture
def redis() -> FakeRedis:
    return FakeRedis(decode_responses=True)

@pytest.fixture
def store(redis: FakeRedis) -> RedisCallState:
    return RedisCallState(redis)
```

Each `FakeRedis()` in a function-scoped fixture gives natural test isolation — no cleanup needed.

- Check TTL value, not actual expiration (avoid `sleep` in tests)
- `stamina.set_testing(True)` in root conftest to disable retries
- `decode_responses` must match production config
- `server.connected = False` to simulate connection failure

→ `redis-testing.md`

## Common Gotchas

1. **TimeoutError ≠ ConnectionError** — see rule #1 above
2. **Blocking commands exhaust pool** — BLPOP/BRPOP/SUBSCRIBE hold connections for full block duration
3. **Pipeline retry was broken with built-in retry pre-v5.0.2** (redis-py #2973, fixed) — stamina around the entire pipeline block remains reasonable defensive practice
4. **`decode_responses=True` corrupts binary data** — use separate clients for binary (msgpack, protobuf)
5. **`health_check_interval` + `retry_on_timeout` can cause RecursionError** (redis-py #3745) — use explicit `Retry` object instead
6. **Forgotten `await` in async pipelines** — `pipe.execute()` returns a coroutine, not results
7. **Pub/Sub is fire-and-forget** — messages published with no subscribers are lost forever
8. **MULTI/EXEC is NOT rollback** — a runtime error in one command doesn't undo others
9. **Async first exception may be raw OSError** — the first connect failure may not be wrapped in `ConnectionError`; catch `OSError` too

## Reference Files

| File | When to Read |
|------|-------------|
| `redis-error-handling.md` | Writing retry logic, catching Redis exceptions, pipeline errors, graceful degradation, circuit breaker |
| `redis-data-structures.md` | Choosing between types, memory optimization, listpack thresholds, consolidating keys |
| `redis-caching.md` | Cache-aside, write-through, stampede prevention, TTL jitter, distributed locks |
| `redis-lua-scripting.md` | Lua scripts: atomic read-modify-write, rate limiters (sliding window/fixed/token bucket), conditional ops (CAS, transfer), bulk ops, redis-py integration (register_script, pipeline, retry), performance, debugging, common mistakes |
| `redis-streams-pubsub.md` | Pub/Sub channels, Streams consumer groups, reconnection handling, XCLAIM recovery |
| `redis-docker.md` | Docker Compose config, persistence (RDB/AOF/hybrid), memory tuning, healthchecks |
| `redis-testing.md` | fakeredis fixtures, isolation, pipeline testing, TTL testing, CI/CD, connection failure simulation |
