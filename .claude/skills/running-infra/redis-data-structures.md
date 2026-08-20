# Redis Data Structures

## Contents

- [Selection Guide](#selection-guide)
- [String](#string)
- [Hash](#hash)
- [Set](#set)
- [Sorted Set](#sorted-set)
- [List](#list)
- [Stream](#stream)
- [HyperLogLog](#hyperloglog)
- [Memory Comparison (approximate)](#memory-comparison-approximate)

## Selection Guide

| Need | Structure | Why |
|------|-----------|-----|
| Simple value, flag, counter | String | O(1) GET/SET/INCR, minimal overhead |
| Object with multiple fields | Hash | O(1) per field, 50–70% less memory than separate Strings |
| Unique membership + set operations | Set | O(1) SADD/SISMEMBER, union/intersect/difference |
| Ordered by score/rank | Sorted Set | O(log n) ZADD/ZRANK, range queries |
| Simple FIFO/LIFO queue | List | O(1) LPUSH/RPOP, message loss acceptable |
| Reliable message queue | Stream | Consumer groups, acknowledgment, persistence |
| Approximate unique count (millions) | HyperLogLog | Fixed 12KB regardless of cardinality |

## String

Most versatile type. Stores text, numbers, serialized objects, binary data.

```python
# Simple value
await r.set("user:42:name", "Alice")
name = await r.get("user:42:name")

# Counter (atomic increment)
await r.incr("visits:page:home")
count = await r.get("visits:page:home")

# Flag with TTL (e.g., rate limit, calling flag)
await r.set("calling:111222", "1", ex=60)
is_calling = await r.exists("calling:111222")

# Batch operations
await r.mset({"k1": "v1", "k2": "v2", "k3": "v3"})
values = await r.mget("k1", "k2", "k3")

# Serialized object
import json
await r.setex(f"cache:user:{uid}", 3600, json.dumps(user_dict))
```

**Memory**: 64 bytes overhead per key + value bytes. For integers ≤ 10000, Redis uses shared objects (0 extra bytes).

## Hash

Best for objects with multiple fields. Single hash = one key in the keyspace.

```python
# Store object fields
await r.hset(f"state:{tid}", mapping={
    "phone": "+998901234567",
    "result": "NOANSWER",
    "started_at": str(time.time()),
})

# Read single field
phone = await r.hget(f"state:{tid}", "phone")

# Read multiple fields (single round-trip)
phone, result = await r.hmget(f"state:{tid}", "phone", "result")

# Read all fields
data = await r.hgetall(f"state:{tid}")  # O(n) — avoid for large hashes

# Delete field
await r.hdel(f"state:{tid}", "phone")

# Field existence
exists = await r.hexists(f"state:{tid}", "result")
```

**Memory optimization**: Hashes with ≤512 fields and ≤64 bytes per value use **listpack** encoding — up to 10x less memory than standard hashtable. Consolidating many small String keys into one Hash is one of the most impactful memory optimizations:

```
# BAD: 1000 separate String keys = ~64KB overhead
user:42:name = "Alice"
user:42:email = "alice@example.com"
user:42:role = "admin"

# GOOD: 1 Hash key = ~1 key overhead + compact listpack
user:42 = {name: "Alice", email: "alice@example.com", role: "admin"}
```

**Listpack thresholds** (redis.conf):
```
hash-max-listpack-entries 512    # max fields before hashtable
hash-max-listpack-value 64       # max bytes per value
```

## Set

Unordered collection of unique strings. O(1) membership test.

```python
# Add members
await r.sadd("online:users", "42", "43", "44")

# Check membership
is_online = await r.sismember("online:users", "42")

# Set operations
common = await r.sinter("group:a", "group:b")    # intersection
all_users = await r.sunion("group:a", "group:b")  # union
only_a = await r.sdiff("group:a", "group:b")      # difference

# Cardinality
count = await r.scard("online:users")

# Remove
await r.srem("online:users", "42")
```

**Memory**: For sets of integers only (≤512 members), Redis uses **intset** encoding — very compact. Mixed types use hashtable.

## Sorted Set

Ordered by floating-point score. Unique members, O(log n) insert/rank.

```python
# Add with scores
await r.zadd("leaderboard", {"alice": 100, "bob": 85, "charlie": 92})

# Top N (descending)
top3 = await r.zrevrange("leaderboard", 0, 2, withscores=True)

# Rank
rank = await r.zrevrank("leaderboard", "alice")  # 0-based

# Score range
mid = await r.zrangebyscore("leaderboard", 80, 95)

# Increment score
await r.zincrby("leaderboard", 5, "bob")

# Priority queue: use score as timestamp for time-ordered processing
import time
await r.zadd("delayed:tasks", {task_id: time.time() + delay_seconds})
# Process: ZPOPMIN or ZRANGEBYSCORE with current time
```

**Memory**: ~100 bytes per element (hashtable + skiplist). Use listpack for small sets:
```
zset-max-listpack-entries 128
zset-max-listpack-value 64
```

## List

Ordered sequence. O(1) at both ends, O(n) middle access.

```python
# Queue (FIFO)
await r.lpush("queue:tasks", "task1", "task2")
task = await r.rpop("queue:tasks")  # "task1"

# Stack (LIFO)
await r.lpush("stack:undo", "action1")
last = await r.lpop("stack:undo")

# Blocking pop (wait for new items)
result = await r.brpop("queue:tasks", timeout=5)

# Recent items (capped list)
await r.lpush("recent:views:42", page_id)
await r.ltrim("recent:views:42", 0, 99)  # keep last 100

# Range
items = await r.lrange("queue:tasks", 0, -1)  # all items, O(n)
```

**Caution**: `LINDEX(n)` and `LRANGE(start, end)` are O(n) for large lists. For random access, use Hash or Sorted Set.

## Stream

Append-only log with consumer groups. Best for reliable message processing.

```python
# Add message
msg_id = await r.xadd("events", {"type": "signup", "user_id": "42"})

# Trim to cap size (approximate for performance)
await r.xadd("events", {"type": "view"}, maxlen=10000, approximate=True)

# Create consumer group
try:
    await r.xgroup_create("events", "workers", id="0", mkstream=True)
except redis.ResponseError as e:
    if "BUSYGROUP" not in str(e):
        raise

# Read with consumer group
results = await r.xreadgroup(
    groupname="workers",
    consumername="worker-1",
    streams={"events": ">"},  # ">" = undelivered only
    count=10,
    block=2000,
)
for stream_name, messages in results:
    for msg_id, fields in messages:
        await process(fields)
        await r.xack("events", "workers", msg_id)
```

→ `redis-streams-pubsub.md` for consumer groups, XCLAIM recovery, and full patterns

## HyperLogLog

Probabilistic unique counting. Fixed 12KB regardless of cardinality. 0.81% standard error.

```python
# Count unique visitors
await r.pfadd("visitors:2026-04-07", user_id)
count = await r.pfcount("visitors:2026-04-07")

# Merge multiple periods
await r.pfmerge("visitors:week", "visitors:mon", "visitors:tue", "visitors:wed")
weekly = await r.pfcount("visitors:week")
```

Use when: counting unique items at scale (millions+) where exact count isn't needed. 12KB vs potentially gigabytes for a Set.

## Memory Comparison (approximate)

| Structure | 1000 items | 100K items | Notes |
|-----------|-----------|-----------|-------|
| String (separate keys) | ~96KB | ~9.6MB | 64B overhead per key |
| Hash (one key, 1000 fields) | ~32KB | N/A (max listpack) | Listpack if ≤128 fields |
| Hash (one key, 100K fields) | N/A | ~6.4MB | Hashtable encoding |
| Set (integers) | ~16KB | ~800KB | Intset encoding |
| Set (strings) | ~72KB | ~7.2MB | Hashtable encoding |
| Sorted Set | ~100KB | ~10MB | Skiplist + hashtable |
| HyperLogLog | 12KB | 12KB | Fixed size, any cardinality |
