# Redis Performance Optimization

## Contents

- [When Lua Is Faster Than Multiple Round-Trips](#when-lua-is-faster-than-multiple-round-trips)
- [EVALSHA vs EVAL Overhead](#evalsha-vs-eval-overhead)
- [Common Lua Patterns](#common-lua-patterns)
- [When NOT to Use Lua](#when-not-to-use-lua)

## 1. Lua Scripting Performance

### When Lua Is Faster Than Multiple Round-Trips

Lua scripts execute atomically on the Redis server. The primary performance benefit comes from eliminating network round-trips. Use Lua when:

1. **Atomic read-modify-write** -- read a value, compute, write back (MULTI/EXEC cannot branch on read values)
2. **Conditional operations** -- set only if some condition holds (beyond what `SET NX/XX` offers)
3. **Multi-step operations that depend on intermediate results** -- where pipeline cannot help because step 2 depends on step 1's output

**Benchmarks (from Coreforge, confirmed with redis-benchmark):**
- Single EVAL wrapping one command: ~4x slower than the bare command (Lua interpreter overhead)
- EVAL with 3 dependent commands vs 3 separate round-trips: ~2-3x faster (saves 2 round-trips)
- EVALSHA with 100 GETs in one script: ~1.9M effective commands/sec vs pipeline ceiling of ~1.4M/sec
- EVALSHA with 5 GETs per call: ~140K calls/sec = ~700K effective GETs/sec vs ~247K individual GETs/sec

**Rule of thumb**: Lua wins when you have 3+ commands that depend on each other's results. For independent commands, pipelines are simpler and nearly as fast.

### EVALSHA vs EVAL Overhead

```python
import redis.asyncio as redis

r = redis.Redis.from_url("redis://localhost:6379/0", decode_responses=True)

# register_script() uses EVALSHA with automatic fallback:
# 1. First call: EVALSHA -> NoScriptError -> SCRIPT LOAD -> EVALSHA (auto)
# 2. Subsequent calls: EVALSHA only (cached by SHA1 hash)
script = r.register_script("""
local current = tonumber(redis.call('GET', KEYS[1]) or 0)
if current + tonumber(ARGV[1]) < 0 then
    return -1
end
return redis.call('INCRBY', KEYS[1], ARGV[1])
""")

# Executes via EVALSHA -- no script body transmitted after first call
result = await script(keys=["balance:42"], args=[-10])
```

**Script caching behavior:**
- Redis caches scripts indefinitely in memory (until `SCRIPT FLUSH` or server restart)
- Cache is NOT persisted across restarts -- scripts are re-loaded on first EVALSHA call
- `register_script()` handles `NoScriptError` transparently: detects the error, runs `SCRIPT LOAD`, retries
- In pipeline context: redis-py checks `SCRIPT EXISTS` before the pipeline, uses `SCRIPT LOAD` if needed, then uses EVALSHA in the pipeline
- Script cache size is typically negligible -- even hundreds of scripts use minimal memory (scripts are just strings)

### Common Lua Patterns

#### Atomic read-modify-write (balance check)

```python
balance_deduct = r.register_script("""
local current = tonumber(redis.call('GET', KEYS[1]) or 0)
if current < tonumber(ARGV[1]) then
    return -1  -- insufficient
end
redis.call('DECRBY', KEYS[1], ARGV[1])
return redis.call('GET', KEYS[1])
""")
```

#### Conditional set (set-if-greater)

```python
set_if_greater = r.register_script("""
local current = tonumber(redis.call('GET', KEYS[1]) or 0)
local new_val = tonumber(ARGV[1])
if new_val > current then
    redis.call('SET', KEYS[1], new_val)
    return 1
end
return 0
""")
```

#### Sliding window rate limiter (sorted set)

```python
rate_limit = r.register_script("""
local key = KEYS[1]
local now = tonumber(ARGV[1])          -- current timestamp ms
local window = tonumber(ARGV[2])       -- window size ms
local limit = tonumber(ARGV[3])        -- max requests
local unique_id = ARGV[4]             -- unique request ID

-- Remove expired entries
redis.call('ZREMRANGEBYSCORE', key, 0, now - window)
-- Count remaining
local count = redis.call('ZCARD', key)
if count >= limit then
    return 0  -- rate limited
end
-- Add current request
redis.call('ZADD', key, now, unique_id)
redis.call('PEXPIRE', key, window)
return 1  -- allowed
""")

# Usage
import time, uuid
allowed = await rate_limit(
    keys=[f"rate:{user_id}"],
    args=[int(time.time() * 1000), 60000, 100, str(uuid.uuid4())],
)
```

#### Bulk conditional update

```python
bulk_set_if_absent = r.register_script("""
local set_count = 0
for i = 1, #KEYS do
    if redis.call('EXISTS', KEYS[i]) == 0 then
        redis.call('SET', KEYS[i], ARGV[i])
        set_count = set_count + 1
    end
end
return set_count
""")
```

### When NOT to Use Lua

1. **Simple single operations** -- `SET`, `GET`, `INCR` don't benefit from Lua wrapper (adds ~4x overhead for zero gain)
2. **Independent commands** -- use pipeline instead (simpler, debuggable, no atomicity needed)
3. **Scripts calling slow commands** -- `KEYS`, `SORT`, `SMEMBERS` on large sets inside Lua blocks ALL clients for the entire duration. Redis is single-threaded; a 200ms Lua script = 200ms freeze for everyone
4. **Large dataset processing** -- iterating over thousands of keys in Lua risks hitting the default 5-second execution limit (`lua-time-limit`). Use application-side logic with SCAN instead
5. **Scripts with heavy computation** -- Lua runs in Redis's main thread. CPU-bound work (JSON parsing, complex math) starves all other clients
6. **Unparameterized scripts** -- each unique script body gets cached separately. Building scripts with string interpolation instead of KEYS/ARGV wastes cache memory

**Memory considerations**: The Lua interpreter itself uses ~30-50KB. Each cached script adds its source as a string. For well-designed apps with parameterized scripts (dozens, not thousands), script cache memory is negligible. If using `lua-replicate-commands` or Redis Functions, scripts persist in the AOF.
