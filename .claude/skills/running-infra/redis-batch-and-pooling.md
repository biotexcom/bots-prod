# MGET/MSET batching and connection-pool sizing

## Contents

- [2. MGET/MSET Batch Operations](#2-mgetmset-batch-operations)
- [3. Connection Pool Sizing](#3-connection-pool-sizing)

## 2. MGET/MSET Batch Operations

### Code Examples with redis-py async

```python
import redis.asyncio as redis

r = redis.Redis.from_url("redis://localhost:6379/0", decode_responses=True)

# --- MSET: set multiple keys in one round-trip ---
await r.mset({"user:1:name": "Alice", "user:2:name": "Bob", "user:3:name": "Charlie"})

# --- MGET: get multiple keys in one round-trip ---
values = await r.mget("user:1:name", "user:2:name", "user:3:name")
# values = ["Alice", "Bob", "Charlie"]  (None for missing keys)

# --- MGET with dynamic key list ---
user_ids = [1, 2, 3, 4, 5]
keys = [f"cache:user:{uid}" for uid in user_ids]
results = await r.mget(*keys)
users = {uid: val for uid, val in zip(user_ids, results, strict=True) if val is not None}

# --- HMGET: get multiple fields from a single hash ---
phone, result, lang = await r.hmget("call:state:42", "phone", "result", "lang")
```

### Optimal Batch Sizes

| Batch size | Throughput | Notes |
|-----------|-----------|-------|
| 1-10 | Baseline | No batching benefit |
| 10-100 | Good | Typical application use |
| 100-1,000 | Optimal | Best throughput-to-memory ratio |
| 1,000-10,000 | High throughput | Monitor memory; chunk if needed |
| >10,000 | Diminishing returns | Risk of blocking Redis + high client memory |

**Benchmarks**: MSET with 100 key/value pairs is ~5x faster than 100 individual SETs. For reads, MGET is ~9x faster than 100 individual GETs.

### MGET vs Pipeline of GETs

| Scenario | Use MGET | Use Pipeline |
|----------|---------|-------------|
| All same command (GET/SET) | Yes -- single command, less parsing | No |
| Mixed commands (GET + HGET + EXISTS) | No | Yes -- pipeline handles any mix |
| Need per-command error handling | No -- MGET fails as one | Yes -- each result independent |
| Cluster mode | Depends -- keys must be same slot | Yes -- auto-routes per command |

**MGET is faster** because it's a single Redis command with one parse cycle. Pipeline sends multiple commands but each is parsed separately. The difference is small (~5-15%) for <100 keys but measurable at scale.

### HMGET for Hash Fields

```python
# Get specific fields from a hash (single round-trip)
name, age, city = await r.hmget("user:42", "name", "age", "city")

# vs HGETALL (returns ALL fields -- avoid for large hashes)
all_fields = await r.hgetall("user:42")  # O(n) where n = field count
```

Prefer HMGET when you need a known subset of fields. HGETALL is wasteful if the hash has 50 fields but you need 3.

### Chunking Large Batches (>1000 keys)

```python
from itertools import batched  # Python 3.12+

async def mget_chunked(
    r: redis.Redis,
    keys: list[str],
    chunk_size: int = 1000,
) -> list[str | None]:
    """MGET with chunking to avoid blocking Redis and high memory spikes."""
    results: list[str | None] = []
    for chunk in batched(keys, chunk_size):
        chunk_results = await r.mget(*chunk)
        results.extend(chunk_results)
    return results

async def mset_chunked(
    r: redis.Redis,
    mapping: dict[str, str],
    chunk_size: int = 1000,
) -> None:
    """MSET with chunking for large batches."""
    items = list(mapping.items())
    for chunk in batched(items, chunk_size):
        await r.mset(dict(chunk))
```

**Why chunk**: A single MGET with 50K keys blocks Redis for the entire scan + response serialization. Chunking at 1K keeps each Redis operation short, allowing other clients to interleave. The total wall-clock time is slightly longer (more round-trips) but latency for other clients stays low.

**Memory overhead**: MGET response for 10K keys with ~100B values each = ~1MB client-side. Redis also buffers the full response before sending. For 100K keys with 1KB values = ~100MB -- both client and server side.

## 3. Connection Pool Sizing

### Formula

```
max_connections = concurrent_coroutines * avg_commands_per_request / (1000 / avg_latency_ms)
```

Simplified: **2-3x the peak number of concurrent Redis operations** your app performs. Since async operations yield during I/O, one connection can serve multiple coroutines -- but only one command at a time per connection.

### Factors

| Factor | Impact |
|--------|--------|
| Concurrent coroutines | More coroutines = more connections needed at peak |
| Average command latency | Higher latency = connection held longer = needs more connections |
| Blocking commands (BLPOP, SUBSCRIBE) | Each holds 1 connection for full block duration -- use dedicated pool |
| Pipeline usage | Pipelines hold connection for entire batch -- reduces connection churn |
| Network latency to Redis | Local: <1ms; Cross-AZ: 1-5ms; Cross-region: 50-200ms |

### ConnectionPool vs BlockingConnectionPool

| Pool type | On exhaustion | Default max | Best for |
|-----------|--------------|-------------|----------|
| `ConnectionPool` | Raises `MaxConnectionsError` immediately | 2^31 (unlimited) | Fast-fail apps; set explicit max |
| `BlockingConnectionPool` | Waits up to `timeout` seconds | 50 | Backpressure; graceful degradation |

```python
# ConnectionPool (default) -- fast-fail on exhaustion
pool = redis.ConnectionPool.from_url(url, max_connections=20)
r = redis.Redis.from_pool(pool)

# BlockingConnectionPool -- waits for available connection
pool = redis.BlockingConnectionPool.from_url(
    url,
    max_connections=20,
    timeout=5,  # wait up to 5s, then raise
)
r = redis.Redis(connection_pool=pool)
```

### Real-World Recommendations

| App type | max_connections | Rationale |
|----------|----------------|-----------|
| Small bot (1-5 users) | 5-10 | Few concurrent operations; mostly sequential |
| Medium API (50-200 req/s) | 20-30 | Burst handling; pipeline usage reduces need |
| High-traffic API (1000+ req/s) | 50-100 | Many concurrent handlers; monitor pool usage |
| Background workers | 5-10 per worker | Workers typically do sequential processing |
| Pub/Sub consumers | Dedicated pool (2-5) | SUBSCRIBE holds connection indefinitely |

### Monitoring Pool Usage

```python
# Check pool stats (works with ConnectionPool)
pool = r.connection_pool
print(f"Created: {pool._created_connections}")  # total created
print(f"Available: {pool.pool.qsize()}")  # idle in pool
print(f"In use: {pool._created_connections - pool.pool.qsize()}")
```

### Signs of Pool Exhaustion

1. `MaxConnectionsError` exceptions (ConnectionPool)
2. Increasing response latency (BlockingConnectionPool -- waiting for connections)
3. Redis `INFO clients` shows `connected_clients` at or near `maxclients`
4. Monitoring shows pool idle count consistently at 0

### Prevention

- Set `max_connections` explicitly (never rely on unlimited default)
- Use separate pools for blocking commands (BLPOP, SUBSCRIBE)
- Close connections properly (`await r.aclose()` in shutdown)
- Use pipeline to batch commands (holds 1 connection for N commands instead of N connections)
- For Pub/Sub: dedicated `Redis()` instance with its own pool
