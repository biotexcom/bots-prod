# SLOWLOG analysis and memory fragmentation

## Contents

- [4. SLOWLOG Detection and Analysis](#4-slowlog-detection-and-analysis)
- [5. Memory Fragmentation](#5-memory-fragmentation)

## 4. SLOWLOG Detection and Analysis

### Commands

```bash
# Get last 10 slow queries
SLOWLOG GET 10

# Get total count of slow queries recorded
SLOWLOG LEN

# Reset the slow log
SLOWLOG RESET
```

Each SLOWLOG entry contains:
- **id**: unique sequential identifier
- **timestamp**: Unix timestamp when the command was logged
- **duration**: execution time in microseconds
- **command**: the slow command and its arguments
- **client IP**: source of the command
- **client name**: if SET via CLIENT SETNAME

### Configuration

```bash
# Default: log commands slower than 10,000 microseconds (10ms)
CONFIG SET slowlog-log-slower-than 10000

# More aggressive: log commands slower than 1ms (for development/debugging)
CONFIG SET slowlog-log-slower-than 1000

# Maximum entries kept in memory (default: 128)
CONFIG SET slowlog-max-len 256

# Disable slow log (not recommended)
CONFIG SET slowlog-log-slower-than -1
```

**Note**: SLOWLOG measures server-side execution time only -- does NOT include network round-trip or client-side time. A command showing 0.5ms in SLOWLOG might take 5ms end-to-end with network latency.

### Common Slow Commands and Alternatives

| Slow command | Time complexity | Alternative | Complexity |
|-------------|----------------|-------------|------------|
| `KEYS pattern` | O(N) entire keyspace | `SCAN match count 100` | O(1) per iteration |
| `SMEMBERS` (large set) | O(N) | `SSCAN cursor count 100` | O(1) per iteration |
| `HGETALL` (large hash) | O(N) | `HSCAN` or `HMGET` specific fields | O(1) per iteration / O(k) |
| `SORT` | O(N+M*log(M)) | Sort application-side | N/A |
| `LRANGE 0 -1` (large list) | O(N) | Paginate: `LRANGE start stop` | O(S+N) for range |
| `ZRANGEBYSCORE` (no LIMIT) | O(log(N)+M) | Add `LIMIT offset count` | O(log(N)+count) |
| `DEL` (large key) | O(M) elements | `UNLINK` (async free) | O(1) keyspace |
| `FLUSHDB` / `FLUSHALL` | O(N) | `FLUSHDB ASYNC` | O(1) (background) |

### Monitoring in Production

```python
import redis.asyncio as redis

async def check_slowlog(r: redis.Redis, count: int = 20) -> list[dict]:
    """Fetch and parse recent slow queries."""
    entries = await r.slowlog_get(count)
    slow_commands = []
    for entry in entries:
        slow_commands.append({
            "id": entry["id"],
            "duration_ms": entry["duration"] / 1000,
            "command": " ".join(str(c) for c in entry["command"][:5]),  # truncate
            "timestamp": entry["start_time"],
        })
    return slow_commands
```

**Production checklist**:
1. Set `slowlog-log-slower-than 5000` (5ms) for early detection
2. Set `slowlog-max-len 256` to retain more history
3. Periodically `SLOWLOG GET` and alert on new entries
4. Investigate any `KEYS`, `SMEMBERS`, `HGETALL`, `SORT` in the log
5. Check for unexpected Lua scripts (EVALSHA) appearing -- may indicate runaway scripts

## 5. Memory Fragmentation

### What mem_fragmentation_ratio Means

```
mem_fragmentation_ratio = used_memory_rss / used_memory
```

| Ratio | Status | Meaning |
|-------|--------|---------|
| < 1.0 | **Severe** | Redis is using swap -- performance collapses (10-100x slower). Increase RAM immediately |
| 1.0 - 1.1 | Optimal | Minimal fragmentation |
| 1.1 - 1.5 | Normal | Moderate fragmentation; no action needed |
| 1.5 - 2.0 | Elevated | Consider enabling activedefrag |
| 2.0 - 3.0 | High | Enable activedefrag or schedule restart |
| > 3.0 | Severe | Restart with RDB reload or aggressive defrag settings |

### Causes of Fragmentation

1. **Many small allocations/deallocations** -- frequent SET/DEL cycles on small keys create memory holes
2. **Large key deletions** -- deleting a 100MB key leaves a large hole that small allocations cannot fill
3. **Variable-size updates** -- replacing a 50B value with a 200B value requires new allocation, old space becomes a fragment
4. **Listpack-to-hashtable conversion** -- when a hash exceeds `hash-max-listpack-entries`, Redis reallocates in a different layout

### Fix: MEMORY PURGE

```bash
# Tell jemalloc to release unused pages back to OS
MEMORY PURGE
```

**Limitations**: Only works with jemalloc allocator (Redis default). May not significantly reduce RSS if fragmentation is from many small holes. Most effective after a burst of large key deletions.

### Fix: Active Defragmentation

```bash
# Enable active defragmentation
CONFIG SET activedefrag yes

# Start defrag when fragmentation exceeds 10%
CONFIG SET active-defrag-threshold-lower 10

# Stop defrag above 100% (aggressive mode)
CONFIG SET active-defrag-threshold-upper 100

# CPU effort: 1% minimum, 25% maximum
CONFIG SET active-defrag-cycle-min 1
CONFIG SET active-defrag-cycle-max 25

# Ignore fragmentation on small allocations
CONFIG SET active-defrag-ignore-bytes 100mb
```

**How it works**: Redis's active defragmentor runs in the background, moving values to consolidate memory. It uses CPU cycles (configurable 1-75%) and works incrementally without blocking the event loop.

**Trade-off**: Uses CPU (1-25% configurable). Enable in production only when fragmentation ratio consistently exceeds 1.5.

### Fix: Restart with RDB Reload

The nuclear option. When Redis loads an RDB file, it allocates memory fresh with zero fragmentation. Schedule during maintenance window:

1. `BGSAVE` -- create fresh RDB
2. Restart Redis -- loads RDB with clean memory layout
3. Fragmentation ratio resets to ~1.0

### INFO MEMORY Fields Explained

```bash
redis-cli INFO memory
```

| Field | Meaning |
|-------|---------|
| `used_memory` | Total bytes allocated by Redis allocator (data + overhead) |
| `used_memory_rss` | Resident Set Size -- actual physical memory from OS perspective |
| `used_memory_peak` | Peak `used_memory` since server start |
| `used_memory_overhead` | Memory used for internal bookkeeping (clients, replication buffers, etc.) |
| `used_memory_dataset` | `used_memory - used_memory_overhead` = actual user data |
| `mem_fragmentation_ratio` | `used_memory_rss / used_memory` -- the key metric |
| `mem_fragmentation_bytes` | Absolute fragmentation in bytes |
| `mem_allocator` | Which allocator (jemalloc, libc, tcmalloc) |
| `allocator_active` | Total active bytes in allocator (includes not-yet-returned pages) |
| `allocator_resident` | Total resident bytes in allocator |
| `allocator_frag_ratio` | Internal allocator fragmentation |
| `allocator_muzzy` | Memory freed but not yet returned to OS (can be reused quickly) |

### MEMORY DOCTOR

```bash
redis-cli MEMORY DOCTOR
```

Returns a human-readable diagnostic report. Checks for:
- High peak memory relative to current usage
- High fragmentation ratio
- Memory over-commitment
- Large allocator RSS vs active ratio

Output is a text string -- useful for quick health checks but not machine-parseable.

### MEMORY USAGE for Per-Key Analysis

```bash
# Bytes used by a specific key (including overhead)
MEMORY USAGE mykey

# With sampling for large collections (default samples=5)
MEMORY USAGE myhash SAMPLES 0  # 0 = exact, no sampling (slower)
MEMORY USAGE myhash SAMPLES 10 # sample 10 elements (faster, approximate)
```

```python
# Find large keys programmatically
async def find_large_keys(r: redis.Redis, pattern: str, threshold_bytes: int) -> list[tuple[str, int]]:
    large_keys = []
    async for key in r.scan_iter(match=pattern, count=100):
        usage = await r.memory_usage(key, samples=5)
        if usage and usage > threshold_bytes:
            large_keys.append((key, usage))
    return sorted(large_keys, key=lambda x: x[1], reverse=True)
```
