# Serialization performance

## 8. Serialization Performance

### Comparison Table

| Format | Encode speed | Decode speed | Size (typical) | Human-readable | Security |
|--------|-------------|-------------|----------------|----------------|----------|
| **json** (stdlib) | 1x baseline | 1x baseline | 1x baseline | Yes | Safe |
| **orjson** | ~10-16x faster | ~5-10x faster | Same as json | Yes | Safe |
| **msgpack** | ~3-5x faster | ~3-5x faster | ~30% smaller | No | Safe |
| **ormsgpack** | ~10-15x faster | ~5-10x faster | ~30% smaller | No | Safe |

### Benchmark Data (Python 3.13, 50 typical objects)

From published benchmarks:
- **orjson.dumps**: ~0.023s (50 objects) -- Rust-backed, fastest JSON
- **ormsgpack.packb**: ~0.024s -- Rust-backed msgpack (orjson fork)
- **msgpack.packb**: ~0.024s -- C-backed, similar speed
- **json.dumps**: ~0.090s -- stdlib, ~4x slower

**Size for a typical dict with 10 string fields:**
- json: ~250 bytes
- msgpack: ~170 bytes (~30% smaller)

### When to Use Each

#### json (stdlib) or orjson -- debuggability

```python
import orjson  # pip install orjson

# Store as JSON -- can inspect with redis-cli
await r.set("user:42", orjson.dumps(user_dict))
data = orjson.loads(await r.get("user:42"))

# orjson handles datetime, UUID, numpy natively
await r.set("event:1", orjson.dumps({"ts": datetime.now(), "id": uuid4()}))
```

**Use when**: data needs to be human-readable (debugging with redis-cli), shared with non-Python consumers, or stored values are inspected in monitoring tools. orjson is a drop-in replacement for json.dumps/loads with 10-16x better performance.

**Note**: When using orjson, set `decode_responses=False` on the Redis client (orjson returns bytes, not str). Or use `orjson.dumps(...).decode()` with `decode_responses=True`.

#### msgpack / ormsgpack -- speed + size

```python
import msgpack  # pip install msgpack

# Compact binary format
await r.set("user:42", msgpack.packb(user_dict, use_bin_type=True))
data = msgpack.unpackb(await r.get("user:42"), raw=False)

# With ormsgpack (Rust-backed, faster)
import ormsgpack  # pip install ormsgpack
await r.set("user:42", ormsgpack.packb(user_dict))
data = ormsgpack.unpackb(await r.get("user:42"))
```

**Use when**: high throughput, bandwidth-sensitive, Redis memory is constrained, data is only consumed by Python. The 30% size reduction compounds at scale (10K cached objects = 30% less Redis memory).

**Must use `decode_responses=False`** on the Redis client -- msgpack output is binary. Use a separate Redis client instance if other code uses `decode_responses=True`.

### Practical Recommendation for Redis Caching

| Priority | Choice | Why |
|----------|--------|-----|
| Default | **orjson** | 10x faster than json, human-readable, safe, no binary client needed |
| Maximum throughput + minimum size | **ormsgpack** | 30% smaller, ~same speed as orjson, requires binary client |
| Interop with non-Python | **json** (stdlib or orjson) | Universal format |

For typical Python async apps: the simplest upgrade from `json.dumps`/`json.loads` is swapping to `orjson` for ~4-10x encode speedup with zero code structure changes (same API). msgpack/ormsgpack is worthwhile when Redis memory is a bottleneck or bandwidth is constrained (cross-region replication).
