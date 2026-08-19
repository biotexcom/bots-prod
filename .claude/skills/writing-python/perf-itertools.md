# itertools Reference (Python 3.12–3.13)

All functions return lazy iterators with O(1) memory unless noted.

## Essential for backend work

**`batched(iterable, n)` (3.12+)** — chunk into tuples of size n.
3.13 adds `strict=True` (ValueError on incomplete final batch).
```python
from itertools import batched
for batch in batched(user_ids, 50):
    await send_bulk_notification(batch)
```

**`chain(*iterables)` / `chain.from_iterable()`** — flatten.
`from_iterable` is lazy for nested iterables.
```python
from itertools import chain
all_results = chain.from_iterable(page['items'] for page in pages)
```

**`islice(iterable, start, stop, step)`** — lazy slicing. No negative indices.
Must consume skipped elements — O(start) to begin yielding.

**`groupby(iterable, key)`** — groups consecutive equal elements.
**Input MUST be sorted by key first.** Group iterator shares underlying iterable — consume before advancing.
```python
from itertools import groupby
events = sorted(events, key=lambda e: e['type'])
for event_type, group in groupby(events, key=lambda e: e['type']):
    process_group(event_type, list(group))
```

**`pairwise(iterable)` (3.10+)** — sliding window of 2. Yields n−1 pairs.
```python
from itertools import pairwise
price_changes = [b - a for a, b in pairwise(daily_prices)]
```

**`accumulate(iterable, func)`** — running accumulation.
```python
from itertools import accumulate
running_totals = list(accumulate([10, 20, 30, 40]))  # [10, 30, 60, 100]
```

**`compress(data, selectors)`** — filter by boolean mask.
**`takewhile/dropwhile`** — take/drop while predicate is true.

## yield from — faster delegation

`yield from sub` delegates at C level — faster than `for item in sub: yield item`.

```python
def flatten(nested):
    for sublist in nested:
        yield from sublist  # C-level delegation, no Python loop overhead
```

## Lazy data pipeline — O(1) memory ETL

Chain generators so each stage processes one item at a time. No intermediate lists.

```python
from itertools import batched

def extract(filenames):
    for f in filenames:
        with open(f) as fh:
            yield from csv.DictReader(fh)

def transform(records):
    for r in records:
        r['email'] = r['email'].lower().strip()
        if float(r.get('amount', 0)) > 0:
            yield r

def load(records, batch_size=100):
    for batch in batched(records, batch_size):
        db.bulk_insert(batch)

# Full pipeline — O(1) memory regardless of dataset size
load(transform(extract(['data_2024.csv', 'data_2025.csv'])))
```

## Memory traps

**`tee(iterable, n)`** — split into n copies. ⚠ O(k) memory where k = max gap between copies.
If one copy advances far ahead, stores all intermediate values. Prefer `list()` for multiple passes.

**`cycle(iterable)`** — repeat forever. ⚠ O(n) memory — saves entire iterable internally.

**`product(*iterables)`** — Cartesian product. ⚠ Pools ALL inputs into memory first — O(n₁+n₂+…).
`combinations` and `permutations` also pool input, O(n) memory.
