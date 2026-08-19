# Lua conditional and bulk operations

## Contents

- [3. Conditional Operations](#3-conditional-operations)
- [4. Bulk Operations](#4-bulk-operations)

## 3. Conditional Operations

### SET-if-greater (compare-and-swap)

```lua
-- Set KEYS[1] to ARGV[1] only if ARGV[1] > current value
local current = tonumber(redis.call('GET', KEYS[1]) or '0')
local new_val = tonumber(ARGV[1])
if new_val > current then
    redis.call('SET', KEYS[1], new_val)
    return 1  -- updated
end
return 0  -- not updated (current >= new)
```

### INCR-if-below-limit

```lua
-- Increment KEYS[1] only if current value < ARGV[1]
local current = tonumber(redis.call('GET', KEYS[1]) or '0')
local limit = tonumber(ARGV[1])
if current < limit then
    return redis.call('INCR', KEYS[1])
end
return redis.error_reply('ERR limit reached: ' .. current)
```

### Atomic transfer between keys

```lua
-- KEYS[1] = source, KEYS[2] = destination
-- ARGV[1] = amount
local src = KEYS[1]
local dst = KEYS[2]
local amount = tonumber(ARGV[1])

if amount <= 0 then
    return redis.error_reply('ERR amount must be positive')
end

local src_balance = tonumber(redis.call('GET', src) or '0')
if src_balance < amount then
    return redis.error_reply('ERR insufficient funds: ' .. src_balance)
end

redis.call('DECRBY', src, amount)
redis.call('INCRBY', dst, amount)
return {
    tonumber(redis.call('GET', src)),
    tonumber(redis.call('GET', dst)),
}
```

### Hash compare-and-swap with version

```lua
-- KEYS[1] = hash key
-- ARGV[1] = field, ARGV[2] = expected_version, ARGV[3] = new_value
local key = KEYS[1]
local field = ARGV[1]
local expected_ver = tonumber(ARGV[2])
local new_value = ARGV[3]

local current_ver = tonumber(redis.call('HGET', key, field .. ':ver') or '0')
if current_ver ~= expected_ver then
    return {0, current_ver}  -- conflict: return current version
end

redis.call('HSET', key, field, new_value, field .. ':ver', current_ver + 1)
return {1, current_ver + 1}  -- success: return new version
```

## 4. Bulk Operations

### Process multiple keys in one call

```lua
-- Batch GET with default values
-- KEYS = list of keys to fetch
-- ARGV[1] = default value for missing keys
local results = {}
local default = ARGV[1]
for i = 1, #KEYS do
    local val = redis.call('GET', KEYS[i])
    if val then
        results[i] = val
    else
        results[i] = default
    end
end
return results
```

### Batch HSET with validation

```lua
-- KEYS[1] = hash key
-- ARGV = alternating field, value, field, value...
-- Validates no empty fields, no values exceeding 1000 chars
local key = KEYS[1]

if #ARGV % 2 ~= 0 then
    return redis.error_reply('ERR odd number of arguments')
end

for i = 1, #ARGV, 2 do
    local field = ARGV[i]
    local value = ARGV[i + 1]
    if #field == 0 then
        return redis.error_reply('ERR empty field name at position ' .. i)
    end
    if #value > 1000 then
        return redis.error_reply('ERR value too long at field ' .. field)
    end
end

-- All validation passed — apply
for i = 1, #ARGV, 2 do
    redis.call('HSET', key, ARGV[i], ARGV[i + 1])
end
return #ARGV / 2  -- number of fields set
```

### Bulk delete with SCAN (safer than KEYS + DEL)

```lua
-- KEYS[1] = pattern (e.g., "session:expired:*")
-- ARGV[1] = count per SCAN iteration (e.g., 100)
-- ARGV[2] = max total deletions (safety limit)
local pattern = KEYS[1]
local count = tonumber(ARGV[1]) or 100
local max_deletes = tonumber(ARGV[2]) or 1000
local cursor = '0'
local deleted = 0

repeat
    local result = redis.call('SCAN', cursor, 'MATCH', pattern, 'COUNT', count)
    cursor = result[1]
    local keys = result[2]
    if #keys > 0 then
        redis.call('UNLINK', unpack(keys))
        deleted = deleted + #keys
    end
    if deleted >= max_deletes then
        break
    end
until cursor == '0'

return deleted
```

**WARNING**: SCAN in Lua scripts is technically non-deterministic. Redis 5.0+ with effects replication (default) allows this. On older Redis with verbatim replication, mixing SCAN with writes is blocked. Also, a large SCAN loop blocks Redis for the entire duration — add the `max_deletes` safety limit.

**Preferred alternative for bulk delete**: Do SCAN on the client side in batches, calling UNLINK per batch. This avoids a long-running Lua script:

```python
async def bulk_delete(r: redis.Redis, pattern: str, batch: int = 100) -> int:
    deleted = 0
    async for key in r.scan_iter(match=pattern, count=batch):
        await r.unlink(key)
        deleted += 1
    return deleted
```
