# Redis Patterns (redis-py async)

## Contents

- [CRITICAL](#critical)
- [HIGH](#high)

Comprehensive Redis patterns for Python 3.13+ async applications using `redis.asyncio`. Covers connection management, data structures, performance, error handling, caching, testing, and Docker deployment.

For async Python patterns (TaskGroup, fire-and-forget, cancellation) → `.claude/skills/writing-python/async.md`
For error handling (exception hierarchies, retry with stamina) → `.claude/skills/writing-python/errors.md`
For Dishka DI integration (scopes, providers) → `.claude/skills/writing-python/layers-dependency-injection.md`
For Docker Compose patterns → `docker.md`

## CRITICAL

### 1. Always catch TimeoutError separately — it is NOT a ConnectionError subclass

This is the most common redis-py mistake. `TimeoutError` inherits directly from `RedisError`, not from `ConnectionError`. Catching only `ConnectionError` silently misses timeouts.

```python
# WRONG — misses TimeoutError
except ConnectionError:
    ...

# CORRECT — catch both
except (ConnectionError, TimeoutError):
    ...

# ALSO CORRECT — OSError covers raw socket errors in async path
except (ConnectionError, TimeoutError, OSError):
    ...
```

Full exception hierarchy → `redis-error-handling.md`

### 2. Async cleanup is mandatory — no async destructor exists

Redis clients leak connections if not explicitly closed. Always use `yield` in DI providers or `async with`:

```python
# Dishka provider (APP scope)
async def redis(self, settings: Settings) -> AsyncIterable[Redis]:
    client: Redis = Redis.from_url(settings.redis_url, decode_responses=True)
    yield client
    await client.aclose()

# Or context manager
async with Redis.from_url(url, decode_responses=True) as r:
    await r.get("key")
```

### 3. Use stamina retry on every Redis operation that leaves the process

Every public method in a Redis repository needs retry. Redis connections can drop mid-operation — without retry, a transient blip becomes a user-visible error.

```python
@stamina.retry(on=(ConnectionError, TimeoutError, OSError), attempts=3, timeout=5)
async def get_state(self, telegram_id: int) -> dict[str, str]:
    return await self._redis.hgetall(f"state:{telegram_id}")
```

When to use stamina vs built-in redis-py retry:
- **Built-in retry** operates at the connection level (retries individual command execution within the client)
- **stamina** operates at the operation level (retries your entire business operation including reconnection)
- Use stamina when your operation involves multiple Redis commands or you want consistent retry behavior across Redis + other I/O

### 4. Never use KEYS in production — use SCAN

`KEYS *` scans the entire keyspace in O(N) and **blocks the Redis event loop** (single-threaded). One KEYS call can freeze Redis for all clients.

```python
# WRONG — blocks Redis
keys = await r.keys("session:*")

# CORRECT — non-blocking iteration
async for key in r.scan_iter(match="session:*", count=100):
    await process(key)
```

### 5. UNLINK instead of DEL for potentially large keys

`DEL` is synchronous — blocks the Redis event loop. Deleting a large key (set with 500K members, list with 1M elements) can block for hundreds of milliseconds.

```python
await r.unlink("large_key")    # O(1) keyspace removal, background memory free
# NOT: await r.delete("large_key")  # blocks until memory freed
```

For small keys (<64 elements), UNLINK delegates to synchronous DEL internally (overhead too low to justify a thread).

## HIGH

### 6. Connection management

```python
import redis.asyncio as redis

# Simple (recommended for most apps)
client = redis.Redis.from_url("redis://localhost:6379/0", decode_responses=True)

# With explicit pool (client OWNS pool — closing client closes pool)
pool = redis.ConnectionPool.from_url("redis://localhost:6379/0", max_connections=20)
client = redis.Redis.from_pool(pool)

# Shared pool (multiple clients — must close pool separately)
pool = redis.ConnectionPool.from_url("redis://localhost:6379/0")
client1 = redis.Redis(connection_pool=pool)
client2 = redis.Redis(connection_pool=pool)
# Close clients THEN pool
```

Key connection parameters:
| Parameter | Default | Recommendation |
|-----------|---------|----------------|
| `max_connections` | 2³¹ (unlimited) | Set to 10–50 (2–3x concurrent requests) |
| `socket_timeout` | 5s | 5s for most apps |
| `socket_connect_timeout` | 5s | 5–10s |
| `health_check_interval` | 0 (disabled) | 30s for long-lived connections |
| `decode_responses` | False | True for text data, False for binary |
| `socket_keepalive` | True | True in production |

**Blocking commands** (`BLPOP`, `BRPOP`, `XREAD(block=...)`) hold a pool connection for the entire block duration. Use a dedicated connection or separate pool to avoid starving other operations.

### 7. Data structure selection

| Type | Key Operations | Time | Memory | Use When |
|------|---------------|------|--------|----------|
| **String** | GET/SET/INCR | O(1) | 64B overhead + value | Flags, counters, simple values, serialized objects |
| **Hash** | HGET/HSET/HMGET | O(1) per field | 50–70% less than separate String keys | Objects with fields (user sessions, call state) |
| **Set** | SADD/SISMEMBER | O(1) | ~60% less than Hash for membership | Unique membership, set operations (union/intersect) |
| **Sorted Set** | ZADD/ZRANK/ZRANGE | O(log n) | ~100B per element | Leaderboards, priority queues, time-sorted data |
| **List** | LPUSH/RPOP/LINDEX | O(1) ends, O(n) middle | Compact for small | Simple queues/stacks, recent items |
| **Stream** | XADD/XREAD | O(1) add | Log-structured | Event logs, consumer groups, at-least-once delivery |
| **HyperLogLog** | PFADD/PFCOUNT | O(1) | Fixed 12KB | Cardinality estimation on large datasets |

**Decision rules:**
- Need object with fields? → **Hash** (consolidate small keys: 5–10x memory reduction vs separate Strings)
- Need membership test + set math? → **Set**
- Need ordering by score? → **Sorted Set**
- Need reliable message queue? → **Stream** (not List — Streams have consumer groups + ack)
- Need simple FIFO? → **List** (if message loss is acceptable)
- Need unique counting at scale? → **HyperLogLog**

Detailed comparison with memory examples → `redis-data-structures.md`

### 8. Pipeline for batching — prefer non-transactional

Pipelining sends multiple commands in a single network round-trip. Non-transactional pipelines are faster (no MULTI/EXEC overhead) and sufficient when atomicity isn't needed:

```python
# Non-transactional (preferred for reads, independent writes)
async with r.pipeline(transaction=False) as pipe:
    pipe.hget(f"state:{tid}", str(cid))
    pipe.get(f"calling:{tid}")
    pipe.hget(f"session:{tid}", "batch")
    state, calling, batch = await pipe.execute()

# Transactional (MULTI/EXEC — when atomicity matters)
async with r.pipeline(transaction=True) as pipe:
    pipe.hset(key, field, value)
    pipe.set(flag_key, "1", ex=60)
    await pipe.execute()  # atomic
```

Optimal batch size: 100–1000 commands. Beyond that, diminishing returns due to memory overhead.

**Pipeline error handling**: non-transactional pipelines allow partial failures — each command is independent. Use `raise_on_error=False` to inspect results individually. Transactional pipelines are NOT rollback — a runtime error in one command doesn't undo others.

**Pipeline retry (redis-py #2973, fixed in v5.0.2)**: older redis-py releases had a bug where, after a `ConnectionError`, the pipeline's command stack could be consumed so the built-in retry replayed an empty pipeline. Fixed by PR #3134 (Feb 2024) — current releases retry pipelines correctly. Still, wrapping pipeline blocks with stamina is reasonable defensive practice for consistent retry behavior:
```python
@stamina.retry(on=(ConnectionError, TimeoutError, OSError), attempts=3, timeout=5)
async def save_with_pipeline(self, key: str, data: dict) -> None:
    async with self._redis.pipeline(transaction=False) as pipe:
        pipe.hset(key, mapping=data)
        pipe.expire(key, 86400)
        await pipe.execute()
```

→ `redis-error-handling.md` for full pipeline error patterns

### 9. Key naming convention

`prefix:entity:id[:field]` — lowercase, colon-separated.

```
call:state:111222           # per-user call state hash
call:calling:111222         # active call flag (string with TTL)
call:session:111222         # session hash (batch, msg_id)
menu:call                   # menu message ID
cache:user:42               # cached user data
lock:order:789              # distributed lock
```

Rules:
- Lowercase, singular nouns, colon delimiters
- Environment prefix for shared clusters: `dev:`, `prod:`
- Short enough for efficiency, long enough to be descriptive

### 10. TTL strategies

```python
# Always set TTL on cache keys (keys without TTL accumulate forever)
await r.setex(f"cache:user:{uid}", 3600, json.dumps(user))

# Add ±10% random jitter to prevent synchronized expirations
import random
ttl = int(base_ttl * (0.9 + 0.2 * random.random()))
await r.setex(key, ttl, value)

# Negative caching: cache misses with short TTL to prevent repeated DB queries
user = await db.fetch(uid)
if user is None:
    await r.setex(f"cache:user:{uid}", 60, "")  # 60s negative cache
    return None
```

Caching patterns (cache-aside, write-through, stampede prevention) → `redis-caching.md`

### 11. Pub/Sub vs Streams — choose correctly

| Feature | Pub/Sub | Streams |
|---------|---------|---------|
| Persistence | None — fire-and-forget | Messages persist in the stream |
| Missed messages | Lost if subscriber offline | Replayable from any position |
| Consumer groups | No | Yes — load balancing + acknowledgment |
| Delivery guarantee | At-most-once | At-least-once (with XACK) |

**Use Pub/Sub** when: ultra-low latency, message loss acceptable (live notifications, cache invalidation signals).
**Use Streams** when: need persistence, replay, consumer groups, or guaranteed delivery.

→ `redis-streams-pubsub.md`
