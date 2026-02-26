# Performance (Python 3.13+)
Before optimizing or choosing data structures, read the skill:
- `~/.claude/skills/python-performance/SKILL.md` and relevant `references/`
## CRITICAL
1. **Right container for the job** — `set` for membership (not list), `deque` for both-ends ops (not list.insert(0)), `dict` for lookup (not list scan)
2. **No O(n²) accidents** — `"".join()` not `+=` in loop, `heapq.nsmallest(k)` not `sorted()[:k]`, generator not materialized list when single-pass
3. **`__slots__` / `dataclass(slots=True)`** — for classes with many instances (56 B vs 344 B per instance)
## HIGH
4. **Lazy over eager** — generators, `range()`, `itertools` when only iterating once; materialize only when need indexing/len/multi-pass
5. **Local variable in tight loops** — `sqrt = math.sqrt` before loop, not `math.sqrt(x)` inside (avoids repeated attribute lookup)
6. **`@functools.cache`** — for pure functions with hashable args; `lru_cache(maxsize=N)` when memory bounded
7. **Type-stable hot paths** — consistent types in loops help CPython 3.11+ specializing interpreter auto-optimize
## MEDIUM
8. **`array.array`** — for large homogeneous numeric data (~8-10x less memory than list of ints)
9. **Eager tasks (3.12+)** — `asyncio.eager_task_factory` for tasks that often complete without await (2-5x faster)
10. **Profile first** — `cProfile`, `py-spy`, `tracemalloc` before optimizing; measure after; don't optimize cold paths
