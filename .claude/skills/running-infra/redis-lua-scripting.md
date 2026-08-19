# Redis Lua Scripting Patterns

## Contents

- [When to Use Lua Scripts](#when-to-use-lua-scripts)
- [Execution Model (CRITICAL)](#execution-model-critical)
- [Lua to Redis Type Conversion](#lua-to-redis-type-conversion)
- [redis.call() vs redis.pcall()](#rediscall-vs-redispcall)
- [1. Atomic Read-Modify-Write](#1-atomic-read-modify-write)

## When to Use Lua Scripts

**Use Lua when:**
- Read-then-write atomically (read a value, decide, write back) — WATCH/MULTI cannot branch on intermediate results
- Multiple commands must be atomic AND conditional (rate limiting, compare-and-swap, transfers)
- Reducing round-trips: 3–5 sequential commands become 1 EVALSHA call
- High contention: WATCH/MULTI retries on every concurrent write; Lua has zero retries

**Use WATCH/MULTI when:**
- Simple independent writes that need atomicity (no reads between them)
- Heavy client-side logic that cannot move to Lua (third-party API calls between steps)
- You need rollback semantics (Lua scripts are NOT rollback either, but at least they don't retry)

**Use plain pipeline when:**
- Independent commands that don't need atomicity (batch reads, independent writes)
- Order matters but atomicity doesn't

## Execution Model (CRITICAL)

Lua scripts block ALL other Redis operations while running. Redis is single-threaded — no other client command can execute during your script.

- **`busy-reply-threshold`** (default: 5000ms / 5 seconds; renamed from `lua-time-limit` in Redis 7.0, the old name remains a backward-compatible alias): After this time, Redis starts accepting commands but responds with BUSY error. The script is NOT killed.
- **`SCRIPT KILL`**: Interrupts a running script, but ONLY if it has NOT performed any write operation. Once a script writes, it must complete — killing it would leave Redis in an inconsistent state.
- **Rule of thumb**: Keep scripts under 1ms for hot paths, under 100ms for batch operations.

## Lua to Redis Type Conversion

| Lua to Redis | Redis to Lua |
|-------------|-------------|
| number -> integer (truncated, no floats) | integer -> number |
| string -> bulk string | bulk string -> string |
| table (array) -> array (stops at first nil) | array -> table |
| `{ok = "text"}` -> status reply | status reply -> `{ok = "text"}` |
| `{err = "text"}` -> error reply | error reply -> `{err = "text"}` |
| false / nil -> null | null -> false |
| true -> integer 1 | |

**Critical gotcha**: Lua numbers become Redis integers. `return 3.14` returns `3`. To return floats, convert to string: `return tostring(3.14)`.

**Critical gotcha**: nil in a Lua table stops array conversion. `{1, 2, nil, 4}` returns `[1, 2]`.

## redis.call() vs redis.pcall()

```lua
-- redis.call(): error propagates immediately to client
redis.call('INCR', KEYS[1])  -- if KEYS[1] is a string, client gets WRONGTYPE error

-- redis.pcall(): error captured in script for handling
local result = redis.pcall('INCR', KEYS[1])
if type(result) == 'table' and result.err then
    return redis.error_reply('ERR custom: ' .. result.err)
end
```

**Use `redis.call()`** for fast-fail behavior (most scripts).
**Use `redis.pcall()`** when you need to handle errors within the script and continue.

## 1. Atomic Read-Modify-Write

### Hash field read-modify-write

```lua
-- Lua: atomically increment a hash field with bounds check
local current = tonumber(redis.call('HGET', KEYS[1], ARGV[1]) or '0')
local delta = tonumber(ARGV[2])
local new_val = current + delta
if new_val < 0 then
    return redis.error_reply('ERR insufficient balance')
end
redis.call('HSET', KEYS[1], ARGV[1], new_val)
return new_val
```

Python integration:
```python
import redis.asyncio as redis

_HASH_RMW = """
local current = tonumber(redis.call('HGET', KEYS[1], ARGV[1]) or '0')
local delta = tonumber(ARGV[2])
local new_val = current + delta
if new_val < 0 then
    return redis.error_reply('ERR insufficient balance')
end
redis.call('HSET', KEYS[1], ARGV[1], new_val)
return new_val
"""

class BalanceStore:
    __slots__ = ("_redis", "_rmw_script")

    def __init__(self, r: redis.Redis) -> None:
        self._redis = r
        self._rmw_script = r.register_script(_HASH_RMW)

    async def adjust(self, user_id: int, field: str, delta: int) -> int:
        return await self._rmw_script(
            keys=[f"balance:{user_id}"],
            args=[field, delta],
        )
```

### Comparison: WATCH/MULTI approach (inferior for this use case)

```python
async def adjust_watch(r: redis.Redis, user_id: int, field: str, delta: int) -> int:
    key = f"balance:{user_id}"

    async def _do(pipe: redis.client.Pipeline) -> None:
        current = int(await pipe.hget(key, field) or 0)
        new_val = current + delta
        if new_val < 0:
            raise ValueError("insufficient balance")
        pipe.multi()
        pipe.hset(key, field, str(new_val))

    # r.transaction() auto-retries on WatchError
    await r.transaction(_do, key)
```

**Why Lua wins here**: Under contention (10+ concurrent writers), WATCH/MULTI retries multiply — each concurrent write triggers a WatchError. Lua has zero retries because it executes atomically.
