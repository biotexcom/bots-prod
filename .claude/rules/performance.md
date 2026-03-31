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
8. **Parallel independent I/O** — `asyncio.TaskGroup` for 2+ independent awaits (DB + Redis + Redis = 3 sequential round-trips → 1 parallel). Sequential only when result of call A is input to call B
9. **TTLCache for repeated lookups** — middleware DB lookups, API metadata fetches. `TTLCache[key, result]` avoids repeating the same query every request. Cache both positive AND negative results
10. **LRU cache for API objects** — `dict[str, Object]` or `@lru_cache` for expensive-to-create API handles (Google Sheets spreadsheet objects, HTTP session tokens). One API call saved per operation
11. **`array.array`** — for large homogeneous numeric data (~8-10x less memory than list of ints)
12. **uvloop + eager_task_factory** — `uvloop.run(main())` for 2-4x faster networking. `loop.set_task_factory(asyncio.eager_task_factory)` for instant sync-path tasks. Both set once in `main.py`
13. **logger.debug for deterministic data** — per-request data that never changes (language, user role) → `logger.debug`, not `logger.info`. Saves structlog pipeline + JSON serialize on every request
14. **Profile first** — `cProfile`, `py-spy`, `tracemalloc` before optimizing; measure after; don't optimize cold paths
