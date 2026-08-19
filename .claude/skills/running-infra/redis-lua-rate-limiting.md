# Lua rate limiting

## Contents

- [Sliding window log (Sorted Set)](#sliding-window-log-sorted-set)
- [Fixed window (INCR + EXPIRE)](#fixed-window-incr-expire)
- [Token bucket](#token-bucket)
- [Rate limiter comparison](#rate-limiter-comparison)

## 2. Rate Limiting

### Sliding window log (Sorted Set)

The most accurate rate limiter. Stores each request as a sorted set member with timestamp as score.

```lua
-- KEYS[1] = rate limit key
-- ARGV[1] = window size in seconds
-- ARGV[2] = max requests
-- ARGV[3] = current timestamp (seconds, float as string)
-- ARGV[4] = unique request ID (e.g., timestamp:uuid)
local key = KEYS[1]
local window = tonumber(ARGV[1])
local limit = tonumber(ARGV[2])
local now = tonumber(ARGV[3])
local request_id = ARGV[4]

-- Remove entries outside the window
redis.call('ZREMRANGEBYSCORE', key, '-inf', now - window)
-- Count remaining
local count = redis.call('ZCARD', key)

if count >= limit then
    -- Over limit: return 0 (denied) and retry-after hint
    local oldest = redis.call('ZRANGE', key, 0, 0, 'WITHSCORES')
    local retry_after = 0
    if #oldest > 0 then
        retry_after = window - (now - tonumber(oldest[2]))
    end
    return {0, count, math.ceil(retry_after)}
end

-- Under limit: add request and set TTL for auto-cleanup
redis.call('ZADD', key, now, request_id)
redis.call('EXPIRE', key, window + 1)
return {1, count + 1, 0}
```

Python:
```python
import time
import uuid

_SLIDING_WINDOW = """
local key = KEYS[1]
local window = tonumber(ARGV[1])
local limit = tonumber(ARGV[2])
local now = tonumber(ARGV[3])
local request_id = ARGV[4]
redis.call('ZREMRANGEBYSCORE', key, '-inf', now - window)
local count = redis.call('ZCARD', key)
if count >= limit then
    local oldest = redis.call('ZRANGE', key, 0, 0, 'WITHSCORES')
    local retry_after = 0
    if #oldest > 0 then
        retry_after = window - (now - tonumber(oldest[2]))
    end
    return {0, count, math.ceil(retry_after)}
end
redis.call('ZADD', key, now, request_id)
redis.call('EXPIRE', key, window + 1)
return {1, count + 1, 0}
"""

class SlidingWindowLimiter:
    __slots__ = ("_redis", "_script")

    def __init__(self, r: redis.Redis) -> None:
        self._redis = r
        self._script = r.register_script(_SLIDING_WINDOW)

    async def allow(
        self, key: str, window: int = 60, limit: int = 100,
    ) -> tuple[bool, int, int]:
        """Returns (allowed, current_count, retry_after_seconds)."""
        now = time.time()
        result = await self._script(
            keys=[f"rate:{key}"],
            args=[window, limit, now, f"{now}:{uuid.uuid4().hex[:8]}"],
        )
        return bool(result[0]), int(result[1]), int(result[2])
```

**Memory**: O(n) per key where n = number of requests in window. Not suitable for limit=100,000.
**Accuracy**: Exact — no boundary bursts.

### Fixed window (INCR + EXPIRE)

Simplest rate limiter. Susceptible to 2x burst at window boundaries.

```lua
-- KEYS[1] = rate limit key (includes window number)
-- ARGV[1] = max requests
-- ARGV[2] = window size in seconds
local key = KEYS[1]
local limit = tonumber(ARGV[1])
local window = tonumber(ARGV[2])

local current = redis.call('INCR', key)
if current == 1 then
    redis.call('EXPIRE', key, window)
end
if current > limit then
    return {0, current, redis.call('PTTL', key)}
end
return {1, current, 0}
```

**Memory**: 1 key per window. Very efficient.
**Accuracy**: Approximate — client can send `limit` requests at end of window N and `limit` at start of window N+1.

### Token bucket

Allows controlled bursts up to bucket capacity with smooth long-term rate.

```lua
-- KEYS[1] = bucket key (hash)
-- ARGV[1] = max_tokens (bucket capacity)
-- ARGV[2] = refill_rate (tokens per second)
-- ARGV[3] = current timestamp (seconds, float as string)
-- ARGV[4] = tokens to consume (usually 1)
local key = KEYS[1]
local max_tokens = tonumber(ARGV[1])
local refill_rate = tonumber(ARGV[2])
local now = tonumber(ARGV[3])
local requested = tonumber(ARGV[4])

local data = redis.call('HGETALL', key)
local tokens, last_refill

if #data == 0 then
    -- First request: start with full bucket
    tokens = max_tokens
    last_refill = now
else
    -- Parse existing state
    local fields = {}
    for i = 1, #data, 2 do fields[data[i]] = data[i + 1] end
    tokens = tonumber(fields['tokens']) or max_tokens
    last_refill = tonumber(fields['last_refill']) or now

    -- Refill based on elapsed time
    local elapsed = now - last_refill
    if elapsed > 0 then
        tokens = math.min(max_tokens, tokens + elapsed * refill_rate)
        last_refill = now
    end
end

-- Try to consume
if tokens >= requested then
    tokens = tokens - requested
    redis.call('HSET', key, 'tokens', tostring(tokens), 'last_refill', tostring(last_refill))
    redis.call('EXPIRE', key, math.ceil(max_tokens / refill_rate) + 1)
    return {1, math.floor(tokens)}
else
    -- Not enough tokens — update refill timestamp but don't consume
    redis.call('HSET', key, 'tokens', tostring(tokens), 'last_refill', tostring(last_refill))
    redis.call('EXPIRE', key, math.ceil(max_tokens / refill_rate) + 1)
    return {0, math.floor(tokens)}
end
```

**Memory**: 1 hash per key (2 fields).
**Accuracy**: Exact. Allows bursts up to `max_tokens`, smooth average of `refill_rate` per second.

### Rate limiter comparison

| Algorithm | Memory | Accuracy | Burst behavior | Best for |
|-----------|--------|----------|----------------|----------|
| Fixed window | 1 key | Approximate | 2x at boundaries | Login throttling, simple APIs |
| Sliding window log | O(n) entries | Exact | No bursts | High-value APIs, audit trails |
| Token bucket | 1 hash (2 fields) | Exact | Controlled bursts | Bursty traffic (mobile apps) |
