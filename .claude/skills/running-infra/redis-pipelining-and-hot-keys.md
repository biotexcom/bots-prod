# Pipeline optimization and hot-key detection

## Contents

- [6. Pipeline Optimization](#6-pipeline-optimization)
- [7. Hot Key Detection and Mitigation](#7-hot-key-detection-and-mitigation)

## 6. Pipeline Optimization

### Non-Transactional Pipeline Performance

Pipelines buffer commands client-side, send them in one TCP write, and read all responses in one TCP read. The performance gain comes from:

1. **Reduced round-trips**: N commands in 1 round-trip instead of N round-trips
2. **Reduced syscalls**: Fewer `send()`/`recv()` calls
3. **Better TCP utilization**: Fills TCP packets more efficiently

**Batch size vs latency tradeoff:**

| Batch size | Throughput improvement | Memory overhead | Latency |
|-----------|----------------------|-----------------|---------|
| 10 | ~3-5x | Negligible | Low |
| 100 | ~8-10x | ~10-50KB | Low |
| 1,000 | ~10-15x | ~100KB-1MB | Moderate |
| 10,000 | ~15-20x (plateau) | ~1-10MB | Higher |
| 100,000 | Marginal over 10K | ~10-100MB | High (blocks Redis) |

**Redis official recommendation**: Send batches of ~10K commands, read replies, send next batch. This balances throughput with memory usage and doesn't block Redis for too long.

### Measuring Pipeline Overhead

```python
import time

# Baseline: individual commands
start = time.perf_counter()
for i in range(1000):
    await r.set(f"bench:{i}", "value")
individual_ms = (time.perf_counter() - start) * 1000

# Pipeline: batched commands
start = time.perf_counter()
async with r.pipeline(transaction=False) as pipe:
    for i in range(1000):
        pipe.set(f"bench:{i}", "value")
    await pipe.execute()
pipeline_ms = (time.perf_counter() - start) * 1000

# Typical result: pipeline 5-15x faster than individual
```

### When to Use Pipeline vs MGET/MSET

| Scenario | Pipeline | MGET/MSET |
|----------|----------|-----------|
| All same type (GET or SET) | Works | **Preferred** (single command, less parsing) |
| Mixed command types | **Required** | N/A |
| Need atomicity | Use `transaction=True` | N/A (MSET is atomic, MGET is not a write) |
| Per-command error isolation | **Yes** (each result separate) | No (all-or-nothing) |
| Cluster compatibility | Better (auto-routes) | Keys must be same slot |

### Pipeline Anti-Patterns

**Nested pipelines (don't)**:
```python
# WRONG -- nested pipeline is just another pipeline on same connection
async with r.pipeline() as pipe1:
    async with r.pipeline() as pipe2:  # creates NEW pipeline, doesn't nest
        pipe2.get("key")
        await pipe2.execute()  # executes independently
    pipe1.set("key", "value")
    await pipe1.execute()
```

There is no nested pipeline concept in Redis. The second `pipeline()` call creates an independent pipeline.

**Pipeline + Lua script combination**:
```python
# Works well: mix Lua scripts with regular commands in one pipeline
async with r.pipeline(transaction=False) as pipe:
    pipe.get("counter:a")
    pipe.evalsha(rate_limit_sha, 1, "rate:user:42", now, window, limit, req_id)
    pipe.hgetall("state:42")
    counter, rate_result, state = await pipe.execute()
```

Note: `register_script()` objects can also be called directly in a pipeline via the `client=` kwarg (e.g. `script(keys=[...], args=[...], client=pipe)`) — see `redis-lua-scripting.md` "Script in pipeline".

**Pipeline retry considerations**:
Wrap the entire pipeline block in stamina retry, not individual commands. See `redis-error-handling.md` for the pipeline retry bug (redis-py #2973).

## 7. Hot Key Detection and Mitigation

### Detection Methods

#### OBJECT FREQ / OBJECT IDLETIME

```bash
# Requires LFU eviction policy
CONFIG SET maxmemory-policy allkeys-lfu

# Get access frequency (logarithmic counter, 0-255)
OBJECT FREQ mykey
# Returns integer: 0 = rarely accessed, 255 = extremely hot

# Get idle time in seconds (works with any eviction policy)
OBJECT IDLETIME mykey
```

**OBJECT FREQ** only works when `maxmemory-policy` is set to `allkeys-lfu` or `volatile-lfu`. The counter is logarithmic -- a value of 100 doesn't mean 100 accesses; it means "very frequently accessed." The 8-bit counter (0-255) uses a probabilistic logarithmic increment.

#### redis-cli --hotkeys

```bash
# Scan all keys and report by access frequency (requires LFU policy)
redis-cli --hotkeys

# Output:
# [db0:3] --- Top 10 hotkeys ---
# 1) "cache:product:42" freq:255
# 2) "session:abc123" freq:200
# ...
```

**How it works**: Uses SCAN to iterate all keys + OBJECT FREQ on each. Can be slow on large keyspaces. Run during low-traffic periods.

#### Application-Level Tracking

```python
from collections import Counter

# Simple request-level tracking
_key_access_counter: Counter[str] = Counter()

async def tracked_get(r: redis.Redis, key: str) -> str | None:
    _key_access_counter[key] += 1
    return await r.get(key)

def get_hot_keys(top_n: int = 10) -> list[tuple[str, int]]:
    return _key_access_counter.most_common(top_n)
```

### Mitigation: Local TTLCache as L1 Cache

Sync redis-py has supported Redis server-assisted client-side caching (the `CLIENT TRACKING` protocol, via `CacheConfig` on RESP3) since v5.1.0/5.1.1 (~Sept 2024), but the async client `redis.asyncio` — which this whole skill is built around — still does not ([redis-py#3916](https://github.com/redis/redis-py/issues/3916), open; [v5.1.1 release](https://github.com/redis/redis-py/releases/tag/v5.1.1)). On async, use an application-level L1 cache:

```python
from cachetools import TTLCache

class CachedRedisReader:
    """L1 TTLCache in front of Redis for hot keys."""

    __slots__ = ("_redis", "_cache")

    def __init__(self, r: redis.Redis, maxsize: int = 1000, ttl: float = 5.0) -> None:
        self._redis = r
        self._cache: TTLCache[str, str | None] = TTLCache(maxsize=maxsize, ttl=ttl)

    async def get(self, key: str) -> str | None:
        if key in self._cache:
            return self._cache[key]
        value = await self._redis.get(key)
        self._cache[key] = value
        return value

    def invalidate(self, key: str) -> None:
        self._cache.pop(key, None)
```

**When to use**:
- Key is read >100 times/second by this process
- Data can be stale for `ttl` seconds (typically 1-10s)
- Multiple processes: each has its own L1 cache (no cross-process coherence without pub/sub invalidation)

**Sizing**: `maxsize` should cover your hot key working set. `ttl` balances staleness vs Redis load. A 5s TTL on a key read 100 times/sec saves ~495 Redis round-trips per 5s window.

### Mitigation: Key Splitting (Cluster)

For Redis Cluster, a hot key concentrates load on one shard. Split the key across multiple hash slots:

```python
import random

REPLICAS = 8

async def get_hot_value(r: redis.Redis, key: str) -> str | None:
    replica_key = f"{key}:{random.randint(0, REPLICAS - 1)}"
    return await r.get(replica_key)

async def set_hot_value(r: redis.Redis, key: str, value: str, ttl: int) -> None:
    async with r.pipeline(transaction=False) as pipe:
        for i in range(REPLICAS):
            pipe.setex(f"{key}:{i}", ttl, value)
        await pipe.execute()
```
