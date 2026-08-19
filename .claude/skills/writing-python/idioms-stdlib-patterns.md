# stdlib Patterns: operator, functools, pathlib

## Contents

- [operator module](#operator-module)
- [functools](#functools)
- [pathlib over os.path](#pathlib-over-ospath)

Read this when choosing between lambda vs operator functions, implementing caching,
or working with file paths.

---

## operator module

**Why:** `attrgetter`/`itemgetter` are faster than lambdas (C implementation) and more
readable for simple attribute/index access. Use lambdas only for expressions.

```python
from operator import attrgetter, itemgetter, methodcaller

# Simple access — use operator
sorted(users, key=attrgetter("name"))
sorted(rows, key=itemgetter(2))
sorted(strings, key=methodcaller("lower"))

# Multi-key sorting
sorted(users, key=attrgetter("department", "name"))
sorted(rows, key=itemgetter(1, 3))

# Expressions — lambda is clearer
sorted(users, key=lambda u: u.age * u.score)
sorted(items, key=lambda x: (x.priority, -x.created_at.timestamp()))
```

---

## functools

### cache vs lru_cache

```python
from functools import cache, lru_cache

# cache — unbounded, simpler. Pure functions with bounded input domain.
@cache
def fibonacci(n: int) -> int:
    return n if n < 2 else fibonacci(n - 1) + fibonacci(n - 2)

# lru_cache — bounded. Memory-sensitive contexts.
@lru_cache(maxsize=256)
def fetch_template(name: str) -> str:
    return load_from_disk(name)
```

### singledispatch — type-based dispatch

```python
from functools import singledispatch

@singledispatch
def serialize(obj) -> str:
    raise TypeError(f"Cannot serialize {type(obj)}")

@serialize.register
def _(obj: str) -> str:
    return f'"{obj}"'

@serialize.register
def _(obj: int | float) -> str:
    return str(obj)

@serialize.register
def _(obj: list) -> str:
    return "[" + ", ".join(serialize(x) for x in obj) + "]"
```

### partial — pre-configured callables

```python
from functools import partial

fetch_json = partial(requests.get, headers={"Accept": "application/json"}, timeout=30)
response = fetch_json("https://api.example.com/users")

# 3.14+: Placeholder for any position
from functools import Placeholder as _
format_price = partial(format, _, ",.2f")
```

### total_ordering — comparison from __eq__ and __lt__

```python
from functools import total_ordering

@total_ordering
class Priority:
    def __init__(self, level: int) -> None:
        self.level = level
    def __eq__(self, other) -> bool:
        return self.level == other.level
    def __lt__(self, other) -> bool:
        return self.level < other.level
    # <=, >, >= auto-generated
```

### reduce — use sparingly

```python
# BAD — reduce for simple aggregation
total = reduce(lambda a, b: a + b, amounts)

# GOOD — builtin
total = sum(amounts)

# OK — reduce for merging dicts
from functools import reduce
import operator
merged = reduce(operator.or_, list_of_dicts)
```

---

## pathlib over os.path

**Why:** Object-oriented, chainable, reads like English. `Path / "sub"` > `os.path.join()`.

```python
from pathlib import Path

filepath = Path(base_dir) / "data" / "config.json"
if filepath.exists():
    data = filepath.read_text(encoding="utf-8")

filename = filepath.name         # "config.json"
ext = filepath.suffix            # ".json"
stem = filepath.stem             # "config"
parent = filepath.parent         # Path("base_dir/data")

# Directory creation
Path("output/reports").mkdir(parents=True, exist_ok=True)

# Globbing
for pyfile in Path("src").rglob("*.py"):
    process(pyfile)

# Read/write shortcuts
config = Path("config.json").read_text(encoding="utf-8")
Path("output.txt").write_text(result, encoding="utf-8")

# 3.14+: copy and move
Path("data.csv").copy("backup/data.csv")
Path("old.txt").move("archive/old.txt")
```
