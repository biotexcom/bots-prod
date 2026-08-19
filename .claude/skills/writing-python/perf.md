# Python Performance & Data Structure Selection (3.14)

## Contents

- [Overview](#overview)
- [When to Use](#when-to-use)
- [Data Structure Decision Table](#data-structure-decision-table)
- [Top Anti-Patterns](#top-anti-patterns)

## Overview
Most Python performance issues come from wrong container choice (list for membership → set), wrong operation (insert(0) → deque), materializing data unnecessarily (list → generator), or async overhead (unbounded concurrency, unnecessary task creation). Choose data structures by their Big O profile, not by habit. Profile before optimizing — fix the top 10% of hot paths.

## When to Use
- Choosing between list, tuple, dict, set, deque, array
- Optimizing hot loops or high-throughput code paths
- Reducing memory footprint (slots, generators, array.array, sys.intern)
- Reviewing code for O(n²) anti-patterns
- Deciding record type: tuple vs namedtuple vs dataclass vs Pydantic
- Picking concurrency model: asyncio vs threading vs multiprocessing
- Choosing serialization: orjson vs stdlib json
- Sizing connection/thread pools

## Data Structure Decision Table

| Need | Use | Why |
|---|---|---|
| Ordered, append/pop at end | `list` | O(1) amortized append/pop, O(1) index |
| Ordered, insert/remove at both ends | `deque` | O(1) both ends (list.insert(0) is O(n)) |
| Fixed collection, hashable | `tuple` | Immutable, less memory than list |
| Named fields, immutable | `namedtuple` | Tuple memory + named access |
| Named fields, mutable, many instances | `dataclass(slots=True)` | 56 B vs 344 B for regular class |
| Key-value mapping | `dict` | O(1) lookup/insert/delete |
| Key-value with defaults | `defaultdict` | 28% faster than setdefault() for new keys |
| Counting | `Counter` | Built-in most_common(), arithmetic |
| Layered config / scoped lookup | `ChainMap` | O(1) new_child, no merge cost |
| Unique elements, fast membership | `set` | O(1) membership (list is O(n)) |
| Immutable set, usable as dict key | `frozenset` | Hashable set |
| Priority queue | `heapq` on list | O(log n) push/pop |
| Sorted search on static data | `bisect` on sorted list | O(log n) search |
| Compact numeric storage | `array.array` | ~8-10x less memory than list of ints |
| API boundary with validation | Pydantic `BaseModel` | Runtime validation (7x slower creation than dataclass) |
| Internal typed dict (no validation) | `TypedDict` | Zero overhead, just a dict at runtime |
| Large numeric computation | numpy (third-party) | Vectorized C operations |

## Top Anti-Patterns

### 1. List for membership check → set (200x faster at 1000 items)
```python
# BAD: O(n) per lookup — 3,850 ns for 1000 items
if item in my_list: ...
# GOOD: O(1) per lookup — 19 ns
my_set = set(my_list)  # one-time O(n), breakeven at ~2 lookups
if item in my_set: ...
```

### 2. String concatenation in loop → join
```python
# BAD: O(n²) — copies on every +=
result = ""
for s in strings:
    result += s
# GOOD: O(n) — single allocation
result = "".join(strings)
```
f-strings win for 1-5 interpolations (0.079 us). `"".join()` wins for 10+ parts (0.217 us vs f-string 0.399 us). Never use `+=` in a loop.

### 3. list.insert(0) → deque.appendleft (31.8x faster)
```python
from collections import deque
# BAD: O(n) per insert
lst.insert(0, item)
# GOOD: O(1) per appendleft
d = deque()
d.appendleft(item)
```

### 4. sorted()[:k] → heapq.nsmallest
```python
import heapq
# k=1 → min()/max(). k small → heapq (22x faster for k=1, n=1M)
# k > n/10 → sorted() wins (1.5-5x faster)
top_10 = heapq.nsmallest(10, data)
```

### 5. Materializing when only iterating once → generator
```python
# list comp: 87,624 B, ~1.5x faster per iteration
# generator:      88 B, 995x less memory
# Use generator for: single-pass, large data, sum()/any()/all()
# Use list comp for: indexing, len(), multiple passes, small data
sum(x * 2 for x in range(10000))  # generator — right choice here
```

### 6. Attribute lookup in tight loop → local variable
```python
# Access speed hierarchy (relative to local = 100%):
# local: 100% | slotted instance: 92% | global: 91%
# class attr: 63% | non-slotted instance: 59% | METHOD: 31%

# Since 3.11: builtins auto-specialize — _len = len is OBSOLETE
# But module.function still benefits from local aliasing:
sqrt = math.sqrt  # LOAD_FAST (1 op) vs LOAD_GLOBAL+LOAD_ATTR (2 ops)
for x in data:
    result = sqrt(x)
```

### 7. Constructor call instead of literal (2x slower)
```python
# BAD: function call overhead (LOAD_GLOBAL + CALL)
d = dict()           # 40 ns
l = list((1, 2, 3))  # 53 ns
s = set((1, 2))      # 83 ns

# GOOD: single BUILD_* opcode
d = {}               # 20 ns (2x faster)
l = [1, 2, 3]        # 30 ns (1.8x faster)
s = {1, 2}           # 46 ns (1.8x faster)
```

### 8. Unbounded async concurrency → Semaphore
```python
import asyncio

# BAD: 10K tasks at once — 1,203 req/s, 1.8 GB RAM, 2.3s P95
results = await asyncio.gather(*[fetch(url) for url in urls])

# GOOD: bounded — 7,891 req/s, 211 MB RAM, 52ms P95
sem = asyncio.Semaphore(50)
async def limited_fetch(url):
    async with sem:
        return await fetch(url)
async with asyncio.TaskGroup() as tg:
    tasks = [tg.create_task(limited_fetch(url)) for url in urls]
```

### 9. Unnecessary task creation for sequential work
```python
# Sequential await: 478 ns per coroutine
# create_task + await: 8.87 us (18.5x overhead!)
# Only create tasks when you need ACTUAL CONCURRENCY (parallel I/O)

# BAD: no concurrency benefit, just overhead
task = asyncio.create_task(fetch_one_thing())
result = await task

# GOOD: direct await when sequential
result = await fetch_one_thing()
```

### 10. Creating HTTP client per request
```python
# BAD: new connection pool every time
for url in urls:
    async with httpx.AsyncClient() as client:
        await client.get(url)

# GOOD: reuse connection pool (keep-alive, TLS session reuse)
async with httpx.AsyncClient() as client:
    for url in urls:
        await client.get(url)
```
