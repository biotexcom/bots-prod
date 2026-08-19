# Python 3.14 features and the quick reference table

## Contents

- [Python 3.14](#python-314)
- [Quick reference table](#quick-reference-table)

## Python 3.14

### t-strings (PEP 750) — template strings for safe construction

```python
from string.templatelib import Template, Interpolation

name = "World"
template = t"Hello {name}!"  # Template object, NOT a string

def html(template: Template) -> str:
    from html import escape
    parts = []
    for part in template:
        if isinstance(part, Interpolation):
            parts.append(escape(str(part.value)))
        else:
            parts.append(part)
    return "".join(parts)

user_input = "<script>alert('xss')</script>"
safe = html(t"<p>{user_input}</p>")
# "<p>&lt;script&gt;alert('xss')&lt;/script&gt;</p>"
```

Use for SQL safety, shell commands, logging templates, i18n.

### Deferred annotations (PEP 649/749) — forward refs just work

```python
# Python 3.14+: no more quotes, no more __future__
@dataclass
class TreeNode:
    value: int
    left: TreeNode | None = None   # just works
    right: TreeNode | None = None

# New introspection module
from annotationlib import get_annotations, Format
get_annotations(TreeNode, format=Format.VALUE)
```

Drop `from __future__ import annotations` when targeting 3.14+.

### except without parentheses (PEP 758)

```python
# Parens optional (without `as`)
try:
    connect()
except TimeoutError, ConnectionRefusedError:
    retry()

# Parens still REQUIRED with `as`:
except (TimeoutError, ConnectionRefusedError) as e:
    log_error(e)
```

### functools.Placeholder — partial for any argument

```python
from functools import partial, Placeholder as _

format_price = partial(format, _, ",.2f")
format_price(1234.5)  # "1,234.50"
```

### heapq max-heap functions — no more negation

```python
import heapq

heapq.heapify_max(data)
largest = heapq.heappop_max(data)
heapq.heappush_max(data, new_value)
```

### uuid7() — time-ordered UUIDs for databases

```python
from uuid import uuid7

pk = uuid7()  # time-ordered + random, ideal for DB primary keys
# uuid4() is random — causes index fragmentation
```

### date.strptime() / time.strptime() — direct parsing

```python
from datetime import date, time

d = date.strptime("2026-03-14", "%Y-%m-%d")  # no more datetime.strptime().date()
t = time.strptime("14:30:00", "%H:%M:%S")
```

### Path.copy() / Path.move()

```python
from pathlib import Path

Path("data.csv").copy("backup/data.csv")
Path("old.txt").move("archive/old.txt")
# Also: copy_into(), move_into() for moving into directories
```

### compression.zstd (PEP 784) — Zstandard in stdlib

```python
from compression import zstd

compressed = zstd.compress(data)
original = zstd.decompress(compressed)
```

Faster and better compression ratio than gzip, now in stdlib.

### InterpreterPoolExecutor (PEP 734) — true parallelism

```python
from concurrent.futures import InterpreterPoolExecutor

with InterpreterPoolExecutor(max_workers=4) as executor:
    results = list(executor.map(cpu_bound_task, data_chunks))
```

Subinterpreters — real parallelism without multiprocessing overhead.

### map(strict=True)

```python
list(map(transform, keys, values, strict=True))  # ValueError if lengths differ
```

### finally control flow warning (PEP 765)

```python
# SyntaxWarning in 3.14 (future SyntaxError)
def f():
    try:
        return compute()
    finally:
        return fallback  # BAD — silently swallows exceptions
```

### asyncio introspection

```bash
python -m asyncio ps 12345      # flat task table
python -m asyncio pstree 12345  # hierarchical async call tree
```

Debug live async bots/servers from another terminal.

---

## Quick reference table

| Feature | Version | Replaces |
|---|---|---|
| `copy.replace(obj, **kw)` | 3.13 | Ad-hoc copy-and-modify |
| `TypeIs` | 3.13 | `TypeGuard` |
| TypeVar defaults | 3.13 | Verbose generic boilerplate |
| ReadOnly TypedDict | 3.13 | No TypedDict immutability |
| `queue.shutdown()` | 3.13 | Poison-pill sentinel |
| `@deprecated()` | 3.13 | Third-party decorators |
| t-strings `t"..."` | 3.14 | Ad-hoc string sanitization |
| Deferred annotations | 3.14 | `from __future__ import annotations` |
| `except A, B:` no parens | 3.14 | `except (A, B):` |
| `functools.Placeholder` | 3.14 | Lambda for non-leading args |
| `heapq.*_max()` | 3.14 | Negation tricks |
| `uuid.uuid7()` | 3.14 | `uuid4()` for DB keys |
| `date.strptime()` | 3.14 | `datetime.strptime().date()` |
| `Path.copy()/move()` | 3.14 | `shutil.copy2()/move()` |
| `compression.zstd` | 3.14 | Third-party zstd/gzip |
| `InterpreterPoolExecutor` | 3.14 | `ProcessPoolExecutor` |
| `map(strict=True)` | 3.14 | No length check in map |
