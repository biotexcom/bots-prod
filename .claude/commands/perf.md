Python performance audit: anti-patterns, data structures, caching, materialization.

## Scope

$ARGUMENTS — file, directory, or description of what to check.

If no argument — scan all production Python files (`call_bot/**/*.py`), excluding `tests/`.

## Preparation

Read skill `~/.claude/skills/python-performance/SKILL.md` and all `references/` files as the checklist for this audit.

## Steps

For each Python file in scope, run sequentially:

### 1. Ruff PERF rules (CLI)

```bash
ruff check --select PERF <file>
```

Auto-detected: unnecessary `list()` in for, incorrect dict method in for, try-except in loop, missing list comprehension.

### 2. Anti-Pattern Scan (AI)

Read file and check for:
- `item in some_list` where list has >10 elements → `set`
- String concatenation with `+=` in loop → `"".join()`
- `list.insert(0, ...)` → `deque.appendleft()`
- `sorted(data)[:k]` or `sorted(data)[-k:]` → `heapq.nsmallest/nlargest`
- `[x for x in ...]` inside `sum()/any()/all()/min()/max()` → generator expression
- `module.func()` repeated in tight loop → local variable (`func = module.func`)

### 3. Data Structure Audit (AI)

For each class/data container:
- `dataclass` without `slots=True` where many instances created → add `slots=True`
- Regular class without `__slots__` with many instances → add `__slots__` or convert to `dataclass(slots=True)`
- `list` used for membership checks → `set`
- Manual counting with `dict` → `Counter`
- Manual `if key not in d: d[key] = default` → `defaultdict`

### 4. Caching Audit (AI)

- Pure functions called repeatedly with same args → `@functools.cache` or `@lru_cache`
- `@cache` on method with `self` → memory leak; suggest `@staticmethod` + `@cache`
- `@cached_property` with `__slots__` → incompatible unless `__dict__` in slots
- Unbounded `@cache` on function with large/unbounded input domain → `@lru_cache(maxsize=N)`

### 5. Materialization Audit (AI)

- List created and iterated only once → generator expression
- `list(generator)` where generator alone works → remove `list()`
- Missing `itertools` usage: `batched()` for chunking, `chain.from_iterable()` for flattening, `groupby()` for grouping sorted data
- `yield from` opportunity: `for item in sub: yield item` → `yield from sub`

### 6. Memory Audit (AI)

- Large homogeneous numeric lists → `array.array`
- Classes with `__dict__` that should use `__slots__` (many instances)
- Data loaded entirely into memory that could be processed lazily (streaming/generators)

## Report Format

For each file with findings:

```
### `path/to/file.py`

**Ruff PERF:** N findings
- line X: description

**Anti-Patterns:** N findings
- line X: description → fix

**Data Structures:** N findings
- line X: description → fix

**Caching:** N findings
- line X: description → fix

**Materialization:** N findings
- line X: description → fix

**Memory:** N findings
- line X: description → fix
```

## Rules

1. Read the global skill + references FIRST — use as checklist
2. Run ruff PERF first (CLI), then AI analysis
3. Only `.py` files, skip `tests/`
4. Show report, DON'T apply fixes automatically
5. After report, ask: "Apply fixes?"
6. Focus on real impact — don't flag cold paths or one-time startup code
7. If no findings — say "No performance issues found"
