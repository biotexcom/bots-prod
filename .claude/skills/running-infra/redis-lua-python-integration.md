# Lua with redis-py, and its performance characteristics

## Contents

- [5. redis-py Integration](#5-redis-py-integration)
- [6. Performance Characteristics](#6-performance-characteristics)

## 5. redis-py Integration

### register_script() — recommended for all Lua usage

```python
import redis.asyncio as redis

r = redis.Redis.from_url("redis://localhost:6379/0", decode_responses=True)

_LUA_CODE = """
local val = redis.call('GET', KEYS[1])
return val and tonumber(val) * tonumber(ARGV[1]) or 0
"""

# Register once (module level or __init__)
multiply = r.register_script(_LUA_CODE)

# Call anywhere — EVALSHA with auto-fallback to SCRIPT LOAD + EVALSHA
result = await multiply(keys=["counter"], args=[5])
```

**How it works internally**:
1. First call: sends EVALSHA with SHA1 of script
2. If NOSCRIPT error: sends SCRIPT LOAD, then retries EVALSHA
3. Subsequent calls: EVALSHA hits cache — single round-trip

### Passing KEYS and ARGV correctly

```python
# KEYS = list of Redis key names accessed by the script
# ARGV = list of argument values (non-key data)
# All values must be strings or numbers (auto-converted to strings)

result = await script(
    keys=["user:42", "user:42:sessions"],  # -> KEYS[1], KEYS[2]
    args=[100, "active", 3600],             # -> ARGV[1], ARGV[2], ARGV[3]
)
```

**CRITICAL**: Every key the script accesses MUST be in the `keys` list. Accessing keys not declared in KEYS breaks Redis Cluster (keys may live on different shards).

### Script in pipeline

```python
pipe = r.pipeline(transaction=False)
pipe.set("counter", "10")
multiply(keys=["counter"], args=[5], client=pipe)  # pass pipeline as client
results = await pipe.execute()
# results[0] = True (SET), results[1] = 50 (script result)
```

**Pipeline safety**: redis-py checks SCRIPT EXISTS before pipeline execution. If missing, sends SCRIPT LOAD. Then EVALSHA runs inside the pipeline. Race condition: between SCRIPT LOAD and EXEC, another client may SCRIPT FLUSH. For mission-critical logic in MULTI/EXEC pipelines, use raw `pipe.eval(lua_code, numkeys, ...)` instead of `register_script()` to send full source.

```python
# Mission-critical: use full source in transactional pipeline
async with r.pipeline(transaction=True) as pipe:
    pipe.get("balance:42")
    pipe.eval(_TRANSFER_SCRIPT, 2, "balance:42", "balance:99", 100)
    results = await pipe.execute()
```

### Handling NoScriptError manually (rare — register_script handles this)

```python
from redis.exceptions import NoScriptError

sha = r.script_load(_LUA_CODE)  # pre-load, get SHA1

try:
    result = await r.evalsha(sha, 1, "mykey", "arg1")
except NoScriptError:
    # Script evicted — reload and retry
    sha = await r.script_load(_LUA_CODE)
    result = await r.evalsha(sha, 1, "mykey", "arg1")
```

### Retry with stamina (wrap the script call)

```python
import stamina
from redis.exceptions import ConnectionError, TimeoutError

@stamina.retry(on=(ConnectionError, TimeoutError, OSError), attempts=3, timeout=5)
async def rate_check(self, user_id: int) -> bool:
    result = await self._rate_script(
        keys=[f"rate:api:{user_id}"],
        args=[60, 100, time.time(), f"{time.time()}:{uuid.uuid4().hex[:8]}"],
    )
    return bool(result[0])
```

### Class pattern for script management

```python
class RedisScripts:
    """Register all Lua scripts once at startup, reuse everywhere."""
    __slots__ = ("rate_limit", "transfer", "cas")

    def __init__(self, r: redis.Redis) -> None:
        self.rate_limit = r.register_script(_RATE_LIMIT_LUA)
        self.transfer = r.register_script(_TRANSFER_LUA)
        self.cas = r.register_script(_CAS_VERSION_LUA)
```

Provide as APP-scope Dishka dependency — scripts are registered once, reused across all requests.

## 6. Performance Characteristics

### When Lua is faster

| Scenario | Without Lua | With Lua | Saving |
|----------|-------------|----------|--------|
| Read-modify-write (1 key) | 3 round-trips (GET + logic + SET) | 1 round-trip | 2 RTTs |
| Rate limit check | 3-4 round-trips (ZREMRANGEBYSCORE + ZCARD + ZADD + EXPIRE) | 1 round-trip | 3 RTTs |
| WATCH/MULTI under contention | N retries per conflict | 0 retries | Eliminates contention |
| Conditional SET | 2 round-trips (GET + conditional SET) | 1 round-trip | 1 RTT |

Each round-trip saved = ~0.1-0.5ms on localhost, ~1-5ms across network.

### When Lua is slower or harmful

| Scenario | Problem |
|----------|---------|
| CPU-bound operations (complex math, string parsing) | Blocks Redis event loop; all other clients wait |
| Large SCAN loops in Lua | Blocks Redis for entire scan duration; 500K keys = seconds of blocking |
| JSON encode/decode of large objects | `cjson.encode()` is fast but memory-intensive for large tables |
| Single simple command (GET, SET, INCR) | Lua overhead > just sending the command directly |
| Script with no data dependencies between commands | Pipeline (non-transactional) is faster — no Lua interpreter overhead |

### Script caching memory

Each script is cached by SHA1 in Redis server memory. Parameterized scripts (using KEYS/ARGV) cache once. Dynamically generated scripts cache separately per unique source — can exhaust memory.

**Anti-pattern**: `f"return redis.call('GET', '{key}')"` — generates unique script per key.
**Correct**: `"return redis.call('GET', KEYS[1])"` — one cached script for all keys.

### Lua-internal performance tips

```lua
-- Cache function references as locals (avoids global table lookup per call)
local redis_call = redis.call
local tonumber = tonumber

-- Use table.concat() instead of string concatenation in loops
local parts = {}
for i = 1, 100 do
    parts[i] = ARGV[i]
end
local result = table.concat(parts, ',')

-- Pre-allocate tables when size is known
local results = {}  -- Lua tables grow dynamically, but pre-sizing avoids rehashing
```
