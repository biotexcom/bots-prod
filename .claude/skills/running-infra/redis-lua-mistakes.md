# Common Lua mistakes, available libraries and the quick reference

## Contents

- [8. Common Mistakes](#8-common-mistakes)
- [Available Lua Libraries in Redis](#available-lua-libraries-in-redis)
- [Quick Reference: Script Template](#quick-reference-script-template)

## 8. Common Mistakes

### Accessing keys not in KEYS array (CRITICAL)

```lua
-- WRONG: hardcoded key name — breaks Redis Cluster
local val = redis.call('GET', 'user:' .. ARGV[1])

-- CORRECT: all keys come from KEYS array
local val = redis.call('GET', KEYS[1])
```

In Redis Cluster, keys are sharded by hash slot. Keys not declared in KEYS may live on a different shard, causing "Lua script attempted to access a non local key in a cluster node" error.

### Non-deterministic commands after writes (Redis < 5.0)

```lua
-- WRONG on Redis < 5.0 (verbatim replication):
redis.call('SET', KEYS[1], 'value')
local t = redis.call('TIME')  -- ERROR: non-deterministic after write

-- Redis 5.0+ (effects replication, default): this is fine
-- Redis < 5.0: read TIME before any writes, or use ARGV for timestamp
```

Non-deterministic commands: `TIME`, `SRANDMEMBER`, `RANDOMKEY`, `SCAN`, `SSCAN`, `HSCAN`, `ZSCAN`.

### Long-running scripts blocking Redis

```lua
-- WRONG: scanning entire keyspace in Lua
local cursor = '0'
repeat
    local result = redis.call('SCAN', cursor, 'MATCH', 'session:*', 'COUNT', 100)
    cursor = result[1]
    -- process 500K keys... blocks Redis for seconds
until cursor == '0'
```

**Fix**: Do bulk operations on the client side with SCAN_ITER, or add strict limits:
```lua
-- Bounded Lua: max 100 iterations, max 1000 deletes
local max_iterations = 100
local iteration = 0
repeat
    ...
    iteration = iteration + 1
    if iteration >= max_iterations then break end
until cursor == '0'
```

### Dynamically generated scripts (memory leak)

```python
# WRONG: unique script per key — fills script cache
script = f"return redis.call('GET', '{key}')"
await r.eval(script, 0)

# CORRECT: parameterized — one cached script
script = "return redis.call('GET', KEYS[1])"
await r.eval(script, 1, key)
```

### Forgetting that Lua arrays are 1-indexed

```lua
-- WRONG: KEYS[0] is nil in Lua (arrays start at 1)
local key = KEYS[0]  -- nil!

-- CORRECT
local key = KEYS[1]  -- first key
```

### Returning nil from script (becomes null/None)

```lua
-- Lua nil converts to Redis null -> Python None
-- If you need to distinguish "not found" from "error", use conventions:
return 0           -- not found (numeric)
return redis.error_reply('ERR not found')  -- error
return false       -- also becomes null in Redis
```

### Modifying KEYS or ARGV tables

```lua
-- WRONG: mutating input tables can cause unexpected behavior
table.insert(KEYS, 'extra_key')
ARGV[1] = nil

-- CORRECT: copy if needed
local my_keys = {}
for i, k in ipairs(KEYS) do my_keys[i] = k end
```

## Available Lua Libraries in Redis

| Library | Purpose | Example |
|---------|---------|---------|
| `cjson` | JSON encode/decode | `cjson.decode(ARGV[1])` |
| `cmsgpack` | MessagePack encode/decode | `cmsgpack.pack({1,2,3})` |
| `struct` | Binary packing (C-like) | `struct.pack('HH', 1, 2)` |
| `bit` | Bitwise operations | `bit.band(0xFF, val)` |
| `math` | Math functions | `math.min()`, `math.ceil()` |
| `string` | String manipulation | `string.format()`, `string.sub()` |
| `table` | Table operations | `table.concat()`, `table.insert()` |
| `os.clock()` | CPU time (only `os` function exposed) | Profiling |

## Quick Reference: Script Template

```python
# 1. Define Lua script as module-level constant
_MY_SCRIPT = """
local key = KEYS[1]
local arg1 = tonumber(ARGV[1])

-- Validate
if not arg1 then
    return redis.error_reply('ERR invalid argument')
end

-- Read
local current = tonumber(redis.call('GET', key) or '0')

-- Modify
local new_val = current + arg1

-- Write
redis.call('SET', key, new_val)

return new_val
"""

# 2. Register once in __init__ or DI provider
class MyService:
    __slots__ = ("_redis", "_script")

    def __init__(self, r: redis.Redis) -> None:
        self._redis = r
        self._script = r.register_script(_MY_SCRIPT)

    # 3. Call with stamina retry
    @stamina.retry(on=(ConnectionError, TimeoutError, OSError), attempts=3, timeout=5)
    async def do_operation(self, key: str, value: int) -> int:
        return await self._script(keys=[key], args=[value])
```
