# Modern CPython Performance (3.11–3.13)

## Contents

- [Python 3.11 — Faster CPython (10-60% faster than 3.10)](#python-311-faster-cpython-10-60-faster-than-310)
- [Python 3.12 — Comprehension Inlining](#python-312-comprehension-inlining)
- [Python 3.13 — Tier 2 IR & Experimental Features](#python-313-tier-2-ir-experimental-features)
- [Patterns That Benefit from Modern CPython](#patterns-that-benefit-from-modern-cpython)
- [Stdlib Function Speedups](#stdlib-function-speedups)

## Python 3.11 — Faster CPython (10-60% faster than 3.10)

**Specializing Adaptive Interpreter (PEP 659):**
- Replaces generic bytecodes with type-specialized versions at runtime after ~8 executions
- Binary ops: up to 10% faster. Subscripts: 10-25%. Function calls: ~20%
- Attribute/global loads: zero dict lookups (cached offsets)
- `LOAD_GLOBAL_BUILTIN`: builtins auto-specialize — `_len = len` trick is obsolete for builtins
- No code changes needed — write type-stable code and it auto-specializes

**Zero-cost exceptions:** `try` blocks have zero overhead when no exception raised (21.5 ns). Only costs when exception is raised (139 ns).

**Other:**
- Lazy frames: recursive calls 1.7x faster
- List comprehensions: 20-30% faster. `list.append()`: 15% faster
- Unicode-key dicts: 23% smaller (no stored hashes)
- `sum()` for small ints: 30% faster
- Strings: 8-16 B smaller (removed wstr)

## Python 3.12 — Comprehension Inlining

**PEP 709: Comprehension inlining — up to 2x faster:**
- List/dict/set comprehensions no longer create a function object
- Inlined directly in the calling scope

**PEP 683: Immortal objects:**
- None, True, False, small ints, interned strings — never refcounted
- Immune to copy-on-write after fork (no refcount mutation)
- Foundation for free-threading

**Eager task factory (`asyncio.eager_task_factory`):**
- Instagram: ~70% of gather() coroutines complete fully synchronously
- All-sync tasks: **8x faster**. Mixed sync/async: **1.4x faster**. CPU savings: **~4%**
- Per-task latency: 2.0 us → 0.6 us
```python
loop = asyncio.get_running_loop()
loop.set_task_factory(asyncio.eager_task_factory)
```

**Other:**
- `asyncio`: ~75% faster in some benchmarks
- `isinstance()` on protocols: 2-20x faster
- `re.sub()/subn()`: 2-3x faster
- `asyncio.current_task()`: 4-6x faster (C implementation)

## Python 3.13 — Tier 2 IR & Experimental Features

### Tier 2 Intermediate Representation (production-ready)

Major architectural addition: hot Tier 1 bytecode is translated to a Tier 2 micro-op IR for further optimization.

**Pipeline:** Tier 1 bytecode → Tier 2 IR (micro-ops) → optimization passes → Tier 2 interpreter

Optimization passes eliminate **~25% of micro-operations** through:
- Guard elimination (type already known from prior checks)
- Redundant operation removal
- Micro-op-level inlining

**Benchmarks (3.13 vs 3.12, pyperformance):**

| Category | Speedup |
|---|---|
| async workloads | **1.22x faster** (up to 1.6x for async_tree) |
| math | 1.07x faster |
| apps | 1.06x faster |
| **Geometric mean** | **1.08x faster (8%)** |

Best: `async_tree_eager_io_tg` **1.61x faster**. Pure Python recursive fib: **17% faster**.
Regressions: `coverage` 1.36x slower, `create_gc_cycles` 1.13x slower.

### Copy-and-Patch JIT (EXPERIMENTAL — do NOT enable)

- Disabled by default. Requires building CPython with `--enable-experimental-jit`
- `PYTHON_JIT` env var was added in 3.13 itself (docs.python.org cmdline reference: "Added in version 3.13")
- Performance: 0-5% improvement at best, some benchmarks slower
- Memory: 10-20% more than interpreter
- Profiler disables JIT for affected code
- **Bottom line:** infrastructure for future versions, not useful today

### Free-Threading / nogil (EXPERIMENTAL in 3.13 — officially supported since 3.14 per PEP 779)

Separate binary `python3.13t` with incompatible ABI.

**Single-threaded overhead: 40-50%** (NOT 5-10% — that's 3.14):
- Fibonacci: 12.4s vs 8.2s (50% slower)
- Flask API: 380ms vs 200ms (47% slower)
- General pyperformance: ~40% slower

**Multi-threaded:** ~2.2x faster than standard for CPU-bound parallel work. But the single-thread penalty means you need ~3-4 threads of pure CPU work just to break even.

**Memory:** 1.6x RSS of standard build. Container minimum: ~1.2-1.5 GB vs ~590-650 MB.

**Ecosystem (mid-2026):** ~180-183 of top 360 PyPI projects with C extensions support it (~50%, per Hugo van Kemenade's tracker; crossed 50% around February 2026). NumPy, Pandas, PyTorch, pydantic, SQLAlchemy — yes. polars, lxml, OpenCV, grpcio — not yet.

Check: `sys._is_gil_enabled()` returns False when GIL is disabled.
Build check: `sysconfig.get_config_var("Py_GIL_DISABLED") == 1`

### Other 3.13 Improvements

| Feature | Improvement |
|---|---|
| `typing` import | ~33% faster |
| `textwrap.indent()` | ~30% faster |
| `io.BufferedReader` iteration | ~49% faster (line iteration) |
| `os.process_cpu_count()` | Container-aware CPU counting |
| Import time (email.utils, enum, functools, threading) | Significantly improved |

### mimalloc

Available but **pymalloc remains default** in standard build. Opt-in: `PYTHONMALLOC=mimalloc`.
Speed: 4-10% faster on some benchmarks. Memory: **1.5x RSS** vs pymalloc.
Required (and cannot be disabled) in free-threaded build for per-thread heaps.
**Bottom line:** leave pymalloc unless profiling shows allocation is a bottleneck.

## Patterns That Benefit from Modern CPython

### Type-stable hot loops (3.11+ specialization)
```python
# Specializes for int — fast path activated after ~8 runs
def sum_ints(items: list[int]) -> int:
    total = 0
    for item in items:
        total += item
    return total

# Mixed types → de-specialization → slower
def sum_mixed(items):  # avoid mixing int/float/str in same loop
    ...
```

Use `specialist` (PyPI) to visualize which bytecodes get specialized.

### TaskGroup over gather (3.11+)
```python
# TaskGroup is faster AND auto-cancels siblings on error
async with asyncio.TaskGroup() as tg:
    task_a = tg.create_task(fetch_a())
    task_b = tg.create_task(fetch_b())
# Both done or both cancelled — structured concurrency
```

### Concurrency Model Guide (3.13)

| Model | Use When | True Parallelism | Data Sharing |
|---|---|---|---|
| `asyncio` | I/O-bound, many connections | No | Direct (single thread) |
| `threading` (GIL) | I/O-bound, simple sharing | No | Direct + locks |
| `multiprocessing` | CPU-bound, isolation needed | Yes | pickle serialization |

**Thread pool sizing:**
- CPU-bound: `CPU_cores + 1`
- I/O-bound: `CPU_cores * utilization * (1 + wait_time / compute_time)`
- Default asyncio pool: `min(32, os.cpu_count() + 4)`
- Align with DB connection pool size

**uvloop:** Drop-in replacement, 2-4x faster networking. TCP echo: ~105K req/s vs ~45K req/s default.
Under heavy load (500 users), default loop showed ~2% failures while uvloop maintained stability.
```python
import uvloop
asyncio.set_event_loop_policy(uvloop.EventLoopPolicy())
```

## Stdlib Function Speedups

| Function | Version | Improvement |
|---|---|---|
| `sum()` (small ints) | 3.11 | ~30% faster |
| `math.comb/perm` | 3.11 | ~10x faster |
| `statistics.mean/stdev` | 3.11 | 2x faster |
| `re.sub/subn` | 3.12 | 2-3x faster |
| `isinstance()` on Protocol | 3.12 | 2-20x faster |
| `asyncio.current_task()` | 3.12 | 4-6x faster |
| `textwrap.indent()` | 3.13 | ~30% faster |
| `io.BufferedReader` lines | 3.13 | ~49% faster |
