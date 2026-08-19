# Memory Footprint Reference (CPython 3.13, 64-bit)

## Contents

- [Scalars](#scalars)
- [Strings](#strings)
- [Containers (empty → populated)](#containers-empty-populated)
- [Record Types (3 int fields: x=1, y=2, z=3)](#record-types-3-int-fields-x1-y2-z3)
- [Async Memory](#async-memory)
- [Lazy vs Materialized](#lazy-vs-materialized)
- [`__slots__` Impact](#-slots-impact)
- [`sys.intern()` for Repeated Strings](#sysintern-for-repeated-strings)
- [`gc.freeze()` Before Fork (multiprocessing)](#gcfreeze-before-fork-multiprocessing)

Measured with `sys.getsizeof()`. Shows container overhead only — not contained objects.

## Scalars

| Type | Bytes | Notes |
|---|---|---|
| `None` | 16 | Singleton |
| `True` / `False` | 28 | Singleton |
| `int(0)` | 28 | Small ints [-5, 256] cached |
| `int(2**30)` | 32 | +4 B per 30 bits |
| `int(2**60)` | 36 | |
| `int(2**120)` | 44 | Arbitrary precision |
| `float(0.0)` | 24 | IEEE 754 double |
| `complex(0,0)` | 32 | Two doubles |

## Strings

| Value | Bytes | Notes |
|---|---|---|
| `""` | 41 | Base overhead |
| `"a"` (ASCII) | 42 | 1 B/char (compact ASCII) |
| `"a" * 100` | 141 | 41 + 100 |
| `"\u00e9"` (Latin-1) | 61 | 1 B/char, different header |
| `"\u4e16"` (UCS-2) | 60 | 2 B/char |
| `"\U0001f600"` (UCS-4) | 64 | 4 B/char |

## Containers (empty → populated)

| Container | Empty | 10 items | 100 items | 1000 items |
|---|---|---|---|---|
| `list` | 56 | 136 | 856 | 8,056 |
| `tuple` | 40 | 120 | 840 | 8,040 |
| `dict` | 64 | 352 | 4,688 | 36,952 |
| `set` | 216 | 728 | 8,408 | 32,984 |
| `frozenset` | 216 | 728 | — | — |
| `deque` | 760 | 760 | 1,288 | 8,680 |
| `OrderedDict` (10) | — | 864 | — | — |
| `defaultdict` (10) | — | 360 | — | — |
| `Counter` (10) | — | 368 | — | — |
| `array.array('i')` | 80 | 144 | 488 | 4,200 |

**Important:** list of 1000 ints = 8,056 (pointers) + ~28,000 (int objects) = ~36 KB total.
`array.array('i', range(1000))` = 4,200 B total (raw C ints, no Python objects).

## Record Types (3 int fields: x=1, y=2, z=3)

| Type | Memory | Notes |
|---|---|---|
| `tuple` | 64 B | Smallest, no field names |
| `namedtuple` | 64 B | Same as tuple (subclass) |
| `__slots__` class | 56 B | No `__dict__` |
| `dataclass(slots=True)` | 56 B | Same as `__slots__` |
| `struct.pack('iii')` | 12 B payload | Raw bytes, no field access by name |
| `dict` / `TypedDict` | 184 B | Full hash table |
| Pydantic `BaseModel` | ~200 B | Validation overhead |
| `dataclass` (regular) | 344 B | Instance 48 B + `__dict__` 296 B |
| Regular class | 344 B | Same as dataclass |

## Async Memory

| Resource | Memory |
|---|---|
| asyncio Task | ~2.2 KB (at 1M scale) |
| Python process idle | ~17 MB |

Compare: Go goroutine ~2.7 KB, Java virtual thread ~1.2 KB, Rust tokio task ~0.2 KB.

## Lazy vs Materialized

| Type | Memory |
|---|---|
| `list(range(10000))` | 80,056 B |
| `(x for x in range(10000))` | 192 B |
| `range(10000)` | 48 B |

## `__slots__` Impact

Regular class instance: 48 B (instance) + 296 B (`__dict__`) = 344 B
Slots class instance: 56 B (no `__dict__`)
**Savings: 84% per instance.** Critical for thousands+ of instances (ORM rows, AST nodes, events).

Attribute access: slotted is **1.36x faster** (0.623s vs 0.847s for 10M ops).
Instantiation: **23% faster** for 1M objects.

```python
@dataclass(slots=True)
class Point:
    x: int
    y: int
    z: int
```

## `sys.intern()` for Repeated Strings

Python auto-interns dict keys but NOT values. For datasets with many repeated string values (city names, status codes, language codes), manual interning saves significant memory.

**Benchmark** (200K-record JSON dataset): 806 MB → 675 MB (**17% savings**), object count reduced by **38%**.

Interned strings also enable O(1) pointer equality instead of O(n) character comparison.

```python
import sys

# Intern repeated values when loading data
city = sys.intern(row["city"])
status = sys.intern(row["status"])
```

**When to use:** repeated categorical strings (status, city, country, language_code).
**When NOT to use:** large strings, unique/temporary strings, user input.

## `gc.freeze()` Before Fork (multiprocessing)

CPython reference counting mutates object headers on every read. After `fork()`, OS copy-on-write shares parent memory, but any Python object access triggers a page copy (refcount increment). GC scanning compounds this.

```python
import gc

# Before forking workers:
gc.freeze()  # moves all objects to permanent generation — GC skips them
# Fork workers here
# In child:
gc.enable()  # only NEW objects get collected
```

Instagram production result: shared memory stays intact after fork, **~50% less memory growth per request**.

Python 3.12+ immortal objects (PEP 683) help: None, True, False, small ints skip refcounting entirely — immune to COW.
