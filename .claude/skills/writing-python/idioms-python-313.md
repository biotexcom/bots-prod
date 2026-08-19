# Python 3.13-3.14 New Features

## Contents

- [copy.replace() — modified copies of immutable objects](#copyreplace-modified-copies-of-immutable-objects)
- [TypeIs (PEP 742) — narrowing both branches](#typeis-pep-742-narrowing-both-branches)
- [TypeVar defaults (PEP 696)](#typevar-defaults-pep-696)
- [ReadOnly TypedDict (PEP 705)](#readonly-typeddict-pep-705)
- [queue.Queue.shutdown() — replace poison pill](#queuequeueshutdown-replace-poison-pill)
- [warnings.deprecated() (PEP 702)](#warningsdeprecated-pep-702)
- [Other 3.13 improvements](#other-313-improvements)

Quick reference for modern Python features. Read this when writing new code or reviewing
code that could benefit from 3.13+/3.14+ idioms.

---

## Python 3.13

### copy.replace() — modified copies of immutable objects

```python
import copy
from dataclasses import dataclass

@dataclass(frozen=True)
class Config:
    host: str = "localhost"
    port: int = 8080
    debug: bool = False

prod = Config()
dev = copy.replace(prod, debug=True, port=3000)
```

Works with dataclasses, namedtuples, datetime, any class with `__replace__()`.

### TypeIs (PEP 742) — narrowing both branches

```python
from typing import TypeIs

def is_valid_order(val: dict | Order) -> TypeIs[Order]:
    return isinstance(val, Order)

def process(val: dict | Order) -> None:
    if is_valid_order(val):
        val.ship()       # type checker: Order
    else:
        parse_order(val) # type checker: dict  <- narrows BOTH branches
```

TypeGuard only narrowed the True branch. TypeIs narrows both. Prefer TypeIs.

### TypeVar defaults (PEP 696)

```python
class Response[T = dict[str, object]]:
    def __init__(self, data: T) -> None:
        self.data = data

r: Response = Response({"ok": True})  # T defaults to dict[str, object]
```

### ReadOnly TypedDict (PEP 705)

```python
from typing import TypedDict, ReadOnly

class AppConfig(TypedDict):
    db_url: ReadOnly[str]
    db_pool_size: ReadOnly[int]
    debug: bool  # mutable
```

### queue.Queue.shutdown() — replace poison pill

```python
import queue

q = queue.Queue()

def worker():
    while True:
        try:
            item = q.get()
            process(item)
            q.task_done()
        except queue.ShutDown:
            break  # clean exit

q.shutdown()  # 3.13+ — also on asyncio.Queue
```

### warnings.deprecated() (PEP 702)

```python
from warnings import deprecated

@deprecated("Use create_order_v2() instead")
def create_order(data):
    ...  # DeprecationWarning at runtime + static type checker warning
```

### Other 3.13 improvements

- Colorized tracebacks by default
- Keyword argument typo suggestions in error messages
- Module shadowing detection
- Improved REPL with multiline editing, paste mode (F3)

---
