# Idioms 8-11 — strings, loops, context managers, anti-idioms

## Contents

- [8. String idioms](#8-string-idioms)
- [9. Loop idioms](#9-loop-idioms)
- [10. Context managers](#10-context-managers)
- [11. Anti-idioms checklist](#11-anti-idioms-checklist)
- [References](#references)

## 8. String idioms

**Why:** f-strings are fastest. `"".join()` is O(n) vs `+=` O(n^2) in loops.

```python
# f-strings only (no % or .format())
f"Hello {name}, you are {age}"
f"{user.name=}"        # debug: "user.name='Alice'"
f"{amount:,.2f}"       # "1,234.56"

# removeprefix/removesuffix (3.9+) — no-op if absent, no fragile slicing
s = s.removeprefix("data_")

# endswith/startswith with tuples
if ext.endswith((".jpg", ".png", ".gif")):

# join over concatenation
result = ", ".join(str(item) for item in items)

# Multiline
from textwrap import dedent
query = dedent("""\
    SELECT name, total FROM users
    JOIN orders ON users.id = orders.user_id
""")
```

---

## 9. Loop idioms

**Why:** Python's iteration protocol is rich — using it avoids off-by-one errors and manual index tracking.

```python
# enumerate — never manual counter
for i, item in enumerate(items):
    print(f"{i}: {item}")
for rank, player in enumerate(leaderboard, start=1):
    print(f"#{rank}: {player.name}")

# zip(strict=True) (3.10+) — ValueError if lengths differ
for name, score in zip(names, scores, strict=True):

# batched (3.12+) — chunking
from itertools import batched
for batch in batched(items, 100):
    await process_batch(batch)

# pairwise (3.10+) — adjacent pairs
from itertools import pairwise
for prev, curr in pairwise(temps):
    delta = curr - prev
```

**Breaking nested loops:** extract to a function and `return`, not flag variables.

**for...else:** runs only if no `break` occurred — useful for "not found" patterns.

---

## 10. Context managers

**Why:** Guarantees cleanup even on exceptions. `with` > `try/finally` for resource management.

```python
# suppress — replace try/except/pass
from contextlib import suppress
with suppress(FileNotFoundError):
    os.remove(temp_file)

# Multiple (3.10+ parenthesized)
with (
    open("input.txt") as src,
    open("output.txt", "w") as dst,
):
    dst.write(src.read())

# @contextmanager for simple custom CMs
from contextlib import contextmanager

@contextmanager
def timer(label: str):
    start = time.perf_counter()
    yield
    elapsed = time.perf_counter() - start
    print(f"{label}: {elapsed:.3f}s")
```

**Async:** `@asynccontextmanager` + `async with`. Class-based: `__aenter__`/`__aexit__`.

---

## 11. Anti-idioms checklist

Quick-scan checklist for code review. Each is a common mistake with a one-line fix.

| Anti-idiom | Fix |
|---|---|
| `type(x) == int` | `isinstance(x, int)` — works for subclasses |
| `except:` / `except Exception: pass` | `except SpecificError as e:` — never swallow |
| `if x == True:` / `if x == False:` | `if x:` / `if not x:` |
| `for i in range(len(items)):` | `for i, item in enumerate(items):` |
| `for key in data.keys():` | `for key in data:` — `.keys()` is redundant |
| `sum([x*x for x in nums])` | `sum(x*x for x in nums)` — generator, no list |
| `if hasattr(obj, "x"): obj.x` | `getattr(obj, "x", None)` — one lookup |
| `"Hello %s" % name` | `f"Hello {name}"` |
| `from os.path import *` | `from pathlib import Path` |
| `global counter` | dataclass or class attribute |
| `if x is 42:` | `if x == 42:` — `is` for singletons only |

---

## References

Read these when you need deeper coverage:

- **`idioms-python-313.md`** — Python 3.13 features (copy.replace, TypeIs, queue.shutdown, deprecated) and Python 3.14 features (t-strings, deferred annotations, uuid7, heapq max, Placeholder, Path.copy, compression.zstd, InterpreterPoolExecutor). Read when writing new code that should use modern features, or reviewing code that could benefit from 3.13+/3.14+ idioms.

- **`idioms-stdlib-patterns.md`** — operator module (attrgetter, itemgetter), functools (cache, lru_cache, singledispatch, partial, total_ordering), pathlib over os.path. Read when choosing between lambda vs operator functions, implementing caching, or working with file paths.

- For **type annotations**: see `tighten-types` skill
- For **async patterns**: see `async-python-patterns` skill
- For **logging idioms**: see `structured-logging` skill
