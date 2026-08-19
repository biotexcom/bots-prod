# Debugging Lua scripts

## Contents

- [redis.log() — server-side logging](#redislog-server-side-logging)
- [Return debug info from script](#return-debug-info-from-script)
- [redis.debug() — LDB debugger only](#redisdebug-ldb-debugger-only)
- [SCRIPT DEBUG (development only, NEVER production)](#script-debug-development-only-never-production)
- [Testing Lua scripts with fakeredis](#testing-lua-scripts-with-fakeredis)
- [MONITOR for tracing (development only)](#monitor-for-tracing-development-only)
- [SLOWLOG for production](#slowlog-for-production)

## 7. Debugging

### redis.log() — server-side logging

```lua
redis.log(redis.LOG_WARNING, 'transfer failed: insufficient funds, key=' .. KEYS[1])
redis.log(redis.LOG_NOTICE, 'rate limit hit: count=' .. tostring(count))
redis.log(redis.LOG_DEBUG, 'entering validation loop, argc=' .. #ARGV)
```

Log levels: `LOG_DEBUG`, `LOG_VERBOSE`, `LOG_NOTICE`, `LOG_WARNING`. Only messages at or above server's `loglevel` config are recorded.

### Return debug info from script

```lua
-- During development: return debug info alongside result
local debug_info = {}
table.insert(debug_info, 'current=' .. tostring(current))
table.insert(debug_info, 'delta=' .. tostring(delta))
table.insert(debug_info, 'new=' .. tostring(new_val))
return {new_val, table.concat(debug_info, '; ')}
```

### redis.debug() — LDB debugger only

```lua
local a = {1, 2, 3}
redis.debug(a)  -- only produces output during SCRIPT DEBUG session; no-op otherwise
```

### SCRIPT DEBUG (development only, NEVER production)

```bash
# Start debugging session (forked mode — non-blocking)
redis-cli --ldb --eval /tmp/my_script.lua mykey , arg1 arg2

# Debugging commands:
# step / s      — execute one line
# continue / c  — run to next breakpoint
# print / p     — show local variables
# print foo     — show specific variable
# break 5 10    — set breakpoints at lines 5 and 10
# abort / a     — stop script
```

Dynamic breakpoints from within script:
```lua
if counter > 100 then redis.breakpoint() end
```

### Testing Lua scripts with fakeredis

```bash
pip install fakeredis[lua]  # installs lupa (Lua interpreter for Python)
```

```python
import pytest
from fakeredis.aioredis import FakeRedis

@pytest.fixture
def redis() -> FakeRedis:
    return FakeRedis(decode_responses=True)

async def test_rate_limiter_allows_under_limit(redis: FakeRedis):
    script = redis.register_script(_SLIDING_WINDOW)
    now = 1000.0
    result = await script(
        keys=["rate:test"],
        args=[60, 5, now, f"{now}:req1"],
    )
    assert result[0] == 1  # allowed
    assert result[1] == 1  # count

async def test_rate_limiter_blocks_over_limit(redis: FakeRedis):
    script = redis.register_script(_SLIDING_WINDOW)
    now = 1000.0
    for i in range(5):
        await script(keys=["rate:test"], args=[60, 5, now, f"{now}:req{i}"])
    result = await script(keys=["rate:test"], args=[60, 5, now, f"{now}:req5"])
    assert result[0] == 0  # denied

async def test_transfer_insufficient_funds(redis: FakeRedis):
    await redis.set("balance:src", "50")
    await redis.set("balance:dst", "100")
    script = redis.register_script(_TRANSFER_LUA)
    with pytest.raises(Exception, match="insufficient funds"):
        await script(keys=["balance:src", "balance:dst"], args=[100])

async def test_cas_version_conflict(redis: FakeRedis):
    await redis.hset("obj:1", mapping={"name": "old", "name:ver": "1"})
    script = redis.register_script(_CAS_VERSION_LUA)
    # Try with wrong version
    result = await script(keys=["obj:1"], args=["name", 99, "new_value"])
    assert result[0] == 0  # conflict
    assert result[1] == 1  # current version
```

**fakeredis Lua limitations**:
- Requires `lupa` C extension (may not compile on all platforms)
- Some edge cases in type conversion may differ from real Redis
- Complex scripts with cjson/cmsgpack/struct may have subtle differences
- For mission-critical Lua scripts, also test against real Redis (Docker in CI)

### MONITOR for tracing (development only)

```bash
# Terminal 1: watch all commands
redis-cli MONITOR

# Terminal 2: run your script
# MONITOR output shows each redis.call() executed by the script
```

### SLOWLOG for production

```bash
redis-cli SLOWLOG GET 10  # last 10 slow commands
redis-cli CONFIG SET slowlog-log-slower-than 1000  # log commands >1ms
```

Lua scripts appear as a single EVALSHA entry with total execution time.
