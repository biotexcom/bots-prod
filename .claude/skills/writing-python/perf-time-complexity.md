# Time Complexity Reference (CPython)

## Contents

- [list (dynamic array)](#list-dynamic-array)
- [tuple (immutable array)](#tuple-immutable-array)
- [dict (hash table, insertion-ordered since 3.7)](#dict-hash-table-insertion-ordered-since-37)
- [set / frozenset (hash table, keys only)](#set-frozenset-hash-table-keys-only)
- [deque (doubly-linked blocks, ~64 pointers/block)](#deque-doubly-linked-blocks-64-pointersblock)
- [str (immutable)](#str-immutable)
- [bytes / bytearray](#bytes-bytearray)
- [collections.defaultdict / OrderedDict / Counter / ChainMap](#collectionsdefaultdict-ordereddict-counter-chainmap)
- [heapq (binary min-heap on list)](#heapq-binary-min-heap-on-list)
- [bisect (binary search on sorted list)](#bisect-binary-search-on-sorted-list)
- [array.array (compact C-typed homogeneous array)](#arrayarray-compact-c-typed-homogeneous-array)

Sources: wiki.python.org/moin/TimeComplexity, docs.python.org, ics.uci.edu

**Variables:** n = container size, k = secondary parameter (slice length, items added, etc.), m = number of maps (ChainMap) or substring length.
**Average case** = uniformly distributed hashes. **Worst case** = pathological hash collisions (O(n) for hash-based ops). In practice, hash-based ops are reliably O(1).

## list (dynamic array)

| Operation | Avg | Worst | Notes |
|---|---|---|---|
| `l[i]` | O(1) | O(1) | Direct offset |
| `l[i] = x` | O(1) | O(1) | |
| `len(l)` | O(1) | O(1) | Stored attribute |
| `l.append(x)` | O(1)* | O(1)* | *amortized, occasional realloc |
| `l.pop()` | O(1) | O(1) | Last element |
| `l.pop(i)` | O(n) | O(n) | Shifts n-i elements |
| `l.pop(0)` | O(n) | O(n) | Shifts all |
| `l.insert(i, x)` | O(n) | O(n) | Shifts n-i elements |
| `del l[i]` | O(n) | O(n) | Shifts n-i elements |
| `x in l` | O(n) | O(n) | Linear scan |
| `l.index(x)` | O(n) | O(n) | Linear scan |
| `l.count(x)` | O(n) | O(n) | Full scan |
| `l[a:b]` get | O(k) | O(k) | k = b-a |
| `del l[a:b]` | O(n) | O(n) | |
| `l[a:b] = t` | O(k+n) | O(k+n) | |
| `l.extend(t)` | O(k) | O(k) | k = len(t) |
| `l + t` | O(n+k) | O(n+k) | New list |
| `l.copy()` / `l[:]` | O(n) | O(n) | Shallow |
| `l.reverse()` | O(n) | O(n) | In-place |
| `l.sort()` | O(n log n) | O(n log n) | Timsort, stable |
| `min(l)` / `max(l)` | O(n) | O(n) | Full scan |
| `l.clear()` | O(1) | O(1) | |

## tuple (immutable array)

Same as list for read operations. Additionally:
| Operation | Avg |
|---|---|
| `hash(t)` | O(n), cached after first call |
| `t + u` | O(n+m) — new tuple |

Less memory than list (40 B empty vs 56 B). Small tuples cached by CPython for reuse.

## dict (hash table, insertion-ordered since 3.7)

| Operation | Avg | Worst |
|---|---|---|
| `d[k]` / `d.get(k)` | O(1) | O(n) |
| `d[k] = v` | O(1) | O(n) |
| `del d[k]` / `d.pop(k)` | O(1) | O(n) |
| `k in d` | O(1) | O(n) |
| `d.setdefault(k, v)` | O(1) | O(n) |
| `d.popitem()` | O(1) | O(1) — LIFO |
| `d.keys/values/items()` | O(1) | O(1) — view creation |
| `for k in d` | O(n) | O(n) |
| `d.update(other)` | O(k) | O(k*n) |
| `d.copy()` | O(n) | O(n) |
| `len(d)` | O(1) | O(1) |
| `next(iter(d))` | O(1) | O(1) — first key |
| `v in d.values()` | O(n) | O(n) — **no hash, linear scan** |

## set / frozenset (hash table, keys only)

| Operation | Avg | Worst |
|---|---|---|
| `x in s` | O(1) | O(n) |
| `s.add(x)` | O(1) | O(n) |
| `s.remove(x)` / `s.discard(x)` | O(1) | O(n) |
| `s.pop()` | O(1) | O(1) |
| `len(s)` | O(1) | O(1) |
| `s.copy()` | O(n) | O(n) |
| `s \| t` (union) | O(n+m) | O(n+m) |
| `s & t` (intersection) | O(min(n,m)) | O(n*m) |
| `s - t` (difference) | O(n) | O(n) |
| `s.difference_update(t)` | O(m) | O(m) |
| `s ^ t` (symmetric diff) | O(n) | O(n*m) |
| `s <= t` (subset) | O(n) | O(n) — O(1) if len(s)>len(t) |
| `s == t` | O(min(n,m)) | O(n) — O(1) if lengths differ |

`frozenset`: same read ops. `hash(fs)` is O(n), cached.

## deque (doubly-linked blocks, ~64 pointers/block)

| Operation | Time | Notes |
|---|---|---|
| `d.append(x)` / `d.appendleft(x)` | O(1) | Both ends |
| `d.pop()` / `d.popleft()` | O(1) | Both ends |
| `d.extend(t)` / `d.extendleft(t)` | O(k) | |
| `d.rotate(k)` | O(k) | |
| `d[0]` / `d[-1]` | O(1) | End access |
| `d[i]` arbitrary | O(n) | Must traverse blocks |
| `d.remove(x)` / `d.count(x)` / `d.index(x)` | O(n) | |
| `x in d` | O(n) | Linear scan |
| `len(d)` | O(1) | |

Thread-safe for append/pop. Supports `maxlen` for sliding windows.

## str (immutable)

| Operation | Time | Notes |
|---|---|---|
| `s[i]` / `len(s)` | O(1) | |
| `s[a:b]` | O(k) | New string |
| `s + t` | O(n+m) | New string |
| `s += t` in loop | O(n²) total | **ANTI-PATTERN** — use `"".join()` |
| `"".join(iterable)` | O(n) | Single allocation |
| `sub in s` / `s.find(sub)` | O(n*m) | Modified Boyer-Moore |
| `s.split()` / `s.replace()` | O(n) | |
| `s.startswith(p)` | O(m) | m = prefix length |
| `hash(s)` | O(n) | Cached after first |

## bytes / bytearray

Same as str for reads. bytearray additionally:
- `ba[i] = x`: O(1)
- `ba.append(x)`: O(1) amortized
- `ba.pop()`: O(1), `ba.pop(i)`: O(n)

## collections.defaultdict / OrderedDict / Counter / ChainMap

**defaultdict:** Same as dict. `__getitem__` calls factory on miss (O(1) for int/list/set). `get()` does NOT call factory.

**OrderedDict:** Same as dict, plus:
- `move_to_end(key)`: O(1)
- `popitem(last=False)`: O(1) — FIFO pop
- ~2.5x more memory than dict

**Counter:** Same as dict, plus:
- `Counter(iterable)`: O(n)
- `c[key]`: O(1), returns 0 for missing
- `most_common()`: O(k log k)
- `most_common(m)`: O(k log m) — uses heapq
- `total()`: O(k), k = unique elements

**ChainMap:**
- `cm[key]`: O(m), m = number of maps (sequential search)
- `cm[key] = v` / `del cm[key]`: O(1) — first map only
- `cm.new_child()`: O(1)

## heapq (binary min-heap on list)

| Operation | Time | Notes |
|---|---|---|
| `heapify(lst)` | O(n) | Floyd's algorithm |
| `heappush(heap, x)` | O(log n) | |
| `heappop(heap)` | O(log n) | |
| `heap[0]` (peek) | O(1) | Min element |
| `heappushpop(heap, x)` | O(log n) | Faster than push+pop |
| `heapreplace(heap, x)` | O(log n) | Pop then push |
| `nsmallest(k, it)` | O(n log k) | Heap of size k |
| `nlargest(k, it)` | O(n log k) | |
| `merge(*iterables)` | O(n log k) | k = num iterables, lazy |

**Choose:** k=1 → `min()`/`max()`. k small → `nsmallest`. k≈n → `sorted()[:k]`.

## bisect (binary search on sorted list)

| Operation | Time | Notes |
|---|---|---|
| `bisect_left/right(a, x)` | O(log n) | Search only |
| `insort_left/right(a, x)` | O(n) | O(log n) search + O(n) insert |

For sorted containers with efficient insertion, use third-party `sortedcontainers.SortedList`.

## array.array (compact C-typed homogeneous array)

Same algorithmic complexity as list. Key difference: ~8-10x less memory for numeric data (4 B per int vs 28 B Python int + 8 B pointer).
