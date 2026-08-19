# Profiling — How to Measure

## Contents

- [Decision tree](#decision-tree)
- [timeit — microbenchmarking](#timeit-microbenchmarking)
- [cProfile — function-level](#cprofile-function-level)
- [line_profiler — line-by-line](#line-profiler-line-by-line)
- [tracemalloc — memory tracking](#tracemalloc-memory-tracking)
- [py-spy — production sampling profiler](#py-spy-production-sampling-profiler)
- [specialist — specialization visualizer (3.11+)](#specialist-specialization-visualizer-311)
- [sys.getsizeof vs pympler](#sysgetsizeof-vs-pympler)
- [Startup time optimization](#startup-time-optimization)
- [re.compile() guidance](#recompile-guidance)
- [Benchmarking philosophy](#benchmarking-philosophy)
- [Real-world profiling wins](#real-world-profiling-wins)

## Decision tree

| Question | Tool | Overhead |
|---|---|---|
| "How fast is this snippet?" | `timeit` | N/A |
| "Which functions are slow?" | `cProfile` + snakeviz | ~15% |
| "Which lines in a function?" | `line_profiler` | High |
| "Where is memory allocated?" | `tracemalloc` | Moderate |
| "What's slow in production?" | `py-spy` | ~2% |
| "How big is this object?" | `sys.getsizeof` (shallow) / `pympler.asizeof` (deep) | N/A |
| "What specializes?" | `specialist` (PyPI) | N/A |
| "Which imports are slow?" | `python -X importtime` | N/A |

## timeit — microbenchmarking

```python
import timeit

# Multiple runs — take minimum (closest to true speed)
times = timeit.repeat(stmt, repeat=5, number=100000)
fastest = min(times)
```

Best practices: Use `min()` of multiple runs. timeit disables GC by default.
Compare relative performance, not absolute. Isolate setup from measurement.

## cProfile — function-level

```bash
python -m cProfile -s cumulative script.py
```

Columns: `ncalls`, `tottime` (excl. subfunctions), `cumtime` (incl. subfunctions).
Deterministic — records every call, adds ~15% overhead.

Visualize with snakeviz for interactive flame graphs:
```bash
pip install snakeviz
python -m cProfile -o output.prof script.py
snakeviz output.prof
```

## line_profiler — line-by-line

```bash
pip install line_profiler
# Add @profile decorator to function
kernprof -l -v script.py
```

Use after cProfile identifies a hot function to find which specific lines are slow.

## tracemalloc — memory tracking

```python
import tracemalloc

tracemalloc.start()
# ... code to measure ...
current, peak = tracemalloc.get_traced_memory()
print(f"Current: {current / 1024:.1f} KB, Peak: {peak / 1024:.1f} KB")

# Find top allocators
snapshot = tracemalloc.take_snapshot()
for stat in snapshot.statistics('lineno')[:10]:
    print(stat)
```

Compare snapshots to find memory leaks:
```python
snapshot1 = tracemalloc.take_snapshot()
# ... run code ...
snapshot2 = tracemalloc.take_snapshot()
for stat in snapshot2.compare_to(snapshot1, 'lineno')[:10]:
    print(stat)
```

## py-spy — production sampling profiler

Non-invasive, attaches to running processes. No code changes needed. Production-safe (~2% overhead).

```bash
pip install py-spy
py-spy record -o profile.svg --pid 12345  # Flame graph
py-spy top --pid 12345                     # Live top-like view
py-spy record --native -o profile.svg ...  # Include C extension frames
```

## specialist — specialization visualizer (3.11+)

Shows which bytecodes get specialized by CPython's adaptive interpreter. Helps find de-specialization in hot paths (mixed types, dynamic attribute access).

```bash
pip install specialist
specialist my_script.py  # Produces annotated HTML showing specialized vs generic opcodes
```

## sys.getsizeof vs pympler

`sys.getsizeof()` — **shallow size only**. A list of 1M items reports only pointer array (~8 MB).
`pympler.asizeof()` — recursive measurement including all contained objects.

```python
import sys
from pympler import asizeof

data = {"key": [1, 2, 3, 4, 5]}
print(sys.getsizeof(data))    # ~232 B (dict structure only)
print(asizeof.asizeof(data))  # ~584 B (with all keys/values)
```

## Startup time optimization

Profile imports:
```bash
python -X importtime -c "import mypackage" 2>&1 | head -20
```

Techniques (ordered by impact):
1. **Lazy imports** — move heavy imports (`pandas`, `boto3`, `numpy`) inside functions that use them. PEP 810 (approved Nov 2025) adds explicit lazy import syntax
2. **`if TYPE_CHECKING:`** — type-only imports never loaded at runtime
3. **Minimize import chains** — one heavy import pulling in 10 others is the real cost
4. **`python -X importtime`** — find the actual bottlenecks before optimizing

pypistats CLI: 104 ms → 35 ms (**2.9x faster**) with lazy imports.

## re.compile() guidance

Python caches ~512 patterns internally. Pre-compile at module level when:
- Pattern used more than once
- Pattern is in a hot path (request handler)
- Need predictable latency (first call shouldn't be slower)

```python
# Module level — one-time cost, predictable
_DATE_RE = re.compile(r"\d{4}-\d{2}-\d{2}")

# In function — 2-10x slower in loops (cache lookup overhead)
for line in lines:
    re.match(r"\d{4}-\d{2}-\d{2}", line)  # avoid
```

## Benchmarking philosophy

1. Write correct code first
2. Profile to find actual bottlenecks (don't guess)
3. Optimize the top 10% of hot paths
4. Re-profile to verify improvement
5. Amdahl's Law: if a function takes 5% of runtime, making it 10x faster saves only 4.5% total
6. Test with realistic data sizes — characteristics change with scale

## Real-world profiling wins

| Technique | Impact |
|---|---|
| Move SQLAlchemy query out of loop (py-spy) | 40% CPU reduction |
| Replace Python loops with Pandas vectorized ops | 85% time reduction (40 min → 6 min) |
| List comprehension → generator in log agent (Datadog) | 65% peak memory reduction |
| Algorithmic change found via cProfile | 3 min → 0.5 sec |
