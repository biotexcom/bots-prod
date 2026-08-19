# Redis Caching Patterns

## Contents

- [Cache-Aside (Lazy Loading)](#cache-aside-lazy-loading)
- [Write-Through](#write-through)
- [TTL Strategies](#ttl-strategies)
- [Cache Stampede Prevention](#cache-stampede-prevention)
- [Key Design](#key-design)
- [Cache Invalidation](#cache-invalidation)
- [Anti-Patterns](#anti-patterns)

## Cache-Aside (Lazy Loading)

Most common pattern. Application manages cache reads and writes explicitly.

```python
async def get_user(self, user_id: int) -> User | None:
    # 1. Check cache
    cached = await self._redis.get(f"cache:user:{user_id}")
    if cached:
        return User.model_validate_json(cached)

    # 2. Cache miss → fetch from DB
    user = await self._repo.get_by_id(user_id)
    if user is None:
        # Negative cache: prevent repeated DB queries for missing keys
        await self._redis.setex(f"cache:user:{user_id}", 60, "")
        return None

    # 3. Populate cache
    await self._redis.setex(
        f"cache:user:{user_id}",
        3600,
        user.model_dump_json(),
    )
    return user
```

Pros: only caches accessed data, graceful DB fallback on cache miss.
Cons: first request always slow, potential staleness within TTL.

## Write-Through

Write to cache and DB synchronously. Cache always consistent.

```python
async def update_user(self, user_id: int, data: dict) -> User:
    user = await self._repo.update(user_id, data)
    await self._redis.setex(
        f"cache:user:{user_id}",
        3600,
        user.model_dump_json(),
    )
    return user
```

Pros: cache always fresh after writes. Cons: increased write latency (two writes per operation), caches data that may never be read.

## TTL Strategies

### Random jitter to prevent thundering herd

When many keys have the same TTL, they expire simultaneously → all clients hit DB at once.

```python
import random

def jittered_ttl(base_ttl: int) -> int:
    """Add ±10% jitter to prevent synchronized expirations."""
    return int(base_ttl * (0.9 + 0.2 * random.random()))

await r.setex(key, jittered_ttl(3600), value)
```

### Negative caching

Cache misses with short TTL to prevent repeated DB queries for keys that don't exist:

```python
result = await db.fetch(key)
if result is None:
    await r.setex(f"cache:{key}", 60, "")  # 60s negative cache
    return None
```

Without negative caching, a missing key causes a DB query on every request.

### TTL by data volatility

| Data type | TTL | Rationale |
|-----------|-----|-----------|
| Static config | 24h+ | Rarely changes |
| User profile | 1h | Changes on user action |
| Session data | 30min | Activity-based |
| API response cache | 5min | Freshness matters |
| Rate limit counter | Window size | Exact timing needed |
| Negative cache (miss) | 60s | Short — data may appear soon |

## Cache Stampede Prevention

### Distributed lock (SETNX)

Only one process refreshes the cache; others wait:

```python
async def get_with_lock(self, key: str) -> str | None:
    cached = await self._redis.get(key)
    if cached:
        return cached

    lock_key = f"lock:{key}"
    # Try to acquire lock (10s TTL as safety net)
    if await self._redis.set(lock_key, "1", nx=True, ex=10):
        try:
            data = await self._fetch_from_db(key)
            await self._redis.setex(key, 3600, data)
            return data
        finally:
            await self._redis.delete(lock_key)
    else:
        # Another process is refreshing — wait and retry
        await asyncio.sleep(0.1)
        return await self._redis.get(key)
```

### Probabilistic early expiration (XFetch)

As TTL approaches 0, probability of background refresh increases. Only one random request triggers refresh:

```python
import random
import math

def should_refresh(remaining_ttl: int, max_ttl: int, beta: float = 1.0) -> bool:
    """Return True if this request should refresh the cache."""
    if remaining_ttl <= 0:
        return True
    # Exponentially increasing probability as TTL approaches 0
    delta = max_ttl - remaining_ttl
    return random.random() < beta * math.exp(-remaining_ttl / max(delta, 1))
```

Use when: high-traffic keys where lock contention is worse than occasional redundant refresh.

## Key Design

### Naming convention

`prefix:entity:id[:field]` — lowercase, colon-separated, singular nouns.

```
cache:user:42                # cached user data
cache:user:42:sessions       # user's session set
lock:order:789               # distributed lock
rate:api:10.0.0.1            # rate limit counter
call:state:111222            # call state hash
call:session:111222          # trainee session hash
```

### Environment namespacing

For shared Redis instances (multiple environments):

```
dev:cache:user:42
staging:cache:user:42
prod:cache:user:42
```

Or use separate DB numbers: `db=0` for prod, `db=1` for test (but note: pub/sub is global across DBs).

## Cache Invalidation

### Direct invalidation (simplest)

Delete cache when data changes:

```python
async def update_user(self, user_id: int, data: dict) -> None:
    await self._repo.update(user_id, data)
    await self._redis.delete(f"cache:user:{user_id}")
```

### Pattern invalidation (with SCAN)

Delete all keys matching a pattern (e.g., all caches for a user):

```python
async def invalidate_user_caches(self, user_id: int) -> None:
    async for key in self._redis.scan_iter(match=f"cache:user:{user_id}:*"):
        await self._redis.unlink(key)
```

### Pub/Sub invalidation

Publish invalidation events for distributed cache coherence:

```python
# On write
await self._redis.publish("cache:invalidate", f"user:{user_id}")

# Subscribers clear their local caches
async for msg in pubsub.listen():
    if msg["type"] == "message":
        local_cache.pop(msg["data"], None)
```

## Anti-Patterns

1. **Caching without TTL** — keys accumulate forever, memory grows unbounded
2. **Cache-then-DB without error handling** — if cache SET fails, stale data persists
3. **Caching mutable objects by reference** — mutating the cached object mutates the cache
4. **Over-caching** — caching data that's rarely read or changes on every access
5. **Ignoring negative caching** — missing keys cause DB queries on every request
6. **Same TTL for all keys** — causes thundering herd on mass expiration
