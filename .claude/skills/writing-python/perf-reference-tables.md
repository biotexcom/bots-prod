# Performance reference tables — records, exceptions, memory, concurrency

## Record Type Comparison (3 int fields)

| Type | Memory | Creation (100K) | Best for |
|---|---|---|---|
| `tuple` | 64 B | 0.019s (1x) | Hot paths, no field names |
| `namedtuple` | 64 B | 0.255s (13.7x) | Immutable records |
| `dataclass(slots=True)` | 56 B | 0.024s | Mutable/frozen records |
| `dict` | 184 B | 0.086s | When keys are dynamic |
| Pydantic `BaseModel` | ~200 B | 0.169s (7x vs dc) | API boundaries only |
| Regular class | 344 B | 0.166s | Avoid if many instances |

**Rule:** `dataclass(frozen=True, slots=True)` for internal data. Pydantic at system boundaries (API, webhook, CSV).

## Exception Handling Performance

```
try/except (no exception): 21.5 ns  — zero-cost since 3.11
try/except (raised):       139 ns   — 6.5x slower
```

| Failure rate | Faster approach | Example |
|---|---|---|
| <10% | EAFP (try/except) | Dict key usually exists |
| >10% | LBYL (if/check) | Dict key often missing |
| Any | `.get()`/`getattr()` | C-level, faster than both |

## Serialization

| Library | dumps (ns) | loads (ns) | vs stdlib |
|---|---|---|---|
| json (stdlib) | 2,650 | 2,220 | baseline |
| orjson | 310 | 839 | **8.5x / 2.6x faster** |
| msgspec | 445 | 850 | 6x / 2.6x faster |
| ujson | 1,640 | 1,460 | 1.6x / 1.5x faster |

`orjson.dumps()` returns `bytes`, not `str`. Pydantic v2 `model_dump_json()` uses Rust serializer internally — already fast.

## Memoization

- `@functools.cache` — unbounded, **40% faster** than lru_cache (skips LRU bookkeeping). Use for: recursive algorithms, bounded input domain, short-lived processes
- `@functools.lru_cache(maxsize=N)` — bounded with LRU eviction. Use for: long-running services, unbounded inputs. `maxsize` power of 2 recommended
- **Method caching pitfall** (Ruff B019): `@lru_cache` on a method captures `self` in key — instances never GC'd. Fix: bind in `__init__`:
  ```python
  def __init__(self):
      self.calculate = functools.lru_cache(128)(self._calculate)
  ```
- `@cached_property` — computed on first access. **3.12:** locking removed — getter can run >1 time under threads. Incompatible with `__slots__`
- **When caching hurts:** unique inputs (100% miss = pure overhead), large results (memory), non-deterministic functions, rapidly changing data

## Memory Quick Reference

| Container (1000 items) | Size |
|---|---|
| `list` | 8,056 B (pointers only) |
| `tuple` | 8,040 B |
| `dict` | 36,952 B |
| `set` | 32,984 B |
| `deque` | 8,680 B |
| `array.array('i')` | 4,200 B |
| `range(1000)` | 48 B (lazy) |
| Generator | 192 B (lazy) |
| asyncio Task | ~2.2 KB |

`sys.getsizeof()` shows container overhead only. A list of 1000 ints = 8,056 + ~28,000 (int objects). `sys.intern()` for repeated string values saves ~17% memory (auto-interns dict keys but NOT values).

## Concurrency Decision

| Model | Best for | True parallelism | Data sharing |
|---|---|---|---|
| `asyncio` | I/O-bound, many connections | No | Direct (single thread) |
| `threading` (GIL) | I/O-bound, simple sharing | No | Direct + locks |
| `multiprocessing` | CPU-bound, isolation | Yes | pickle serialization |

**Free-threading (3.13t):** Experimental in 3.13, **40-50% single-thread overhead** — do NOT use in production on 3.13. Officially supported since 3.14 (PEP 779; for which versions are current, see https://devguide.python.org/versions/), where overhead drops to ~5-10%.

**Thread pool sizing:** CPU-bound = `cores + 1`. I/O-bound = `cores * utilization * (1 + wait_time / compute_time)`. Default asyncio pool: `min(32, cpu_count + 4)`.

**TaskGroup vs gather():** TaskGroup is faster + auto-cancels siblings on error. Use TaskGroup for all new code.

**Eager task factory (3.12+):** Instagram: ~70% of gather() coroutines complete synchronously → 4% CPU savings, 8x faster for all-sync tasks:
```python
loop = asyncio.get_running_loop()
loop.set_task_factory(asyncio.eager_task_factory)
```

**uvloop:** 2-4x faster networking than default event loop. One-liner: `asyncio.set_event_loop_policy(uvloop.EventLoopPolicy())`

## Detailed References

For full Big O tables, memory footprints, CPython internals, and profiling tools:
- `perf-time-complexity.md` — all operations on list, tuple, dict, set, deque, str, bytes, heapq, bisect, Counter, OrderedDict, ChainMap, array.array
- `perf-memory.md` — sys.getsizeof for scalars, containers, record types; sys.intern(); gc.freeze()
- `perf-modern-cpython.md` — Python 3.11-3.13 performance features: specializing interpreter, Tier 2 IR, JIT status, free-threading status, eager tasks
- `perf-itertools.md` — itertools patterns (batched, chain, groupby, pairwise), lazy pipelines, yield from, memory traps
- `perf-profiling.md` — profiling tools decision tree (timeit, cProfile, line_profiler, tracemalloc, py-spy, specialist), startup time optimization
