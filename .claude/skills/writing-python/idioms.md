# Python 3.13-3.14 Idioms & Clean Code

## Contents

- [1. Truthiness](#1-truthiness)
- [2. Guard clauses](#2-guard-clauses)
- [3. Walrus operator `:=`](#3-walrus-operator)
- [4. EAFP vs LBYL](#4-eafp-vs-lbyl)
- [5. Unpacking](#5-unpacking)
- [6. Comprehensions & generators](#6-comprehensions-generators)
- [7. Default values & None handling](#7-default-values-none-handling)

Every pattern: BAD -> GOOD with **why** it matters and **when NOT** to apply.
Target: Python 3.13+/3.14+. Backend context: bots, APIs, FastAPI, async services.

For Python 3.13/3.14 new features -> read `idioms-python-313.md`
For operator/functools/pathlib patterns -> read `idioms-stdlib-patterns.md`

---

## 1. Truthiness

**Why:** Python's truthiness protocol (`__bool__`, `__len__`) gives clean, readable checks.
The trap: `0`, `""`, `False`, `[]` are falsy but often valid values.

```python
# BAD
if len(items) > 0:
if len(name) == 0:

# GOOD — emptiness check
if items:
if not name:
```

```python
# BAD — 0 is falsy but valid timeout
def set_timeout(x):
    if x:  # skips 0!
        self.timeout = x

# GOOD — explicit None check when 0/""/False/[] are valid
def set_timeout(x):
    if x is not None:
        self.timeout = x
```

**Rule:** `if x:` = "non-empty/non-zero". `if x is not None:` = "was explicitly set".

---

## 2. Guard clauses

**Why:** Flat code is easier to read. Each guard removes one concern, leaving the happy path unindented. Maximum 2 nesting levels.

```python
# BAD — deep nesting
async def handle(update):
    if update.message:
        if update.message.text:
            if update.message.text.startswith("/start"):
                user = await get_user(update.message.from_user.id)
                if user:
                    await send_welcome(user)

# GOOD — guard clauses
async def handle(update):
    if not update.message or not update.message.text:
        return
    text = update.message.text
    if not text.startswith("/start"):
        return
    user = await get_user(update.message.from_user.id)
    if not user:
        await register_user(update.message.from_user)
        return
    await send_welcome(user)
```

**When NOT:** Simple if/else with two short branches — `return x if cond else y` is fine.

---

## 3. Walrus operator `:=`

**Why:** Eliminates duplicate calls and the read-then-check pattern. Use for specific patterns, not cleverness.

```python
# While loops (strongest case)
while chunk := f.read(8192):
    process(chunk)

# Regex
if match := re.search(r"(\d+)%", text):
    discount = int(match.group(1))

# Comprehension filter+transform (avoid calling transform twice)
results = [y for x in data if (y := transform(x)) is not None]

# any() with capture
if any((found := item) > threshold for item in data):
    print(f"First above: {found}")
```

**When NOT:** Don't nest walrus operators. If two lines are clearer, use two lines.

---

## 4. EAFP vs LBYL

**Why:** Since Python 3.11+, `try` blocks have **zero cost** when no exception is raised.
Exceptions cost ~10-100x (traceback creation). EAFP also eliminates race conditions (file exists check -> open).

```python
# BEST for dicts — avoids the debate entirely
value = config.get(key, default)

# BEST for attributes
return getattr(obj, "name", "Unknown")

# EAFP for files — eliminates TOCTOU race
try:
    return Path(filepath).read_text()
except FileNotFoundError:
    return None

# Type conversion
def parse_int(s: str) -> int | None:
    try:
        return int(s)
    except (ValueError, TypeError):
        return None
```

**When LBYL:** Failure is the common case in a tight loop, or the check is cheap and obvious.

---

## 5. Unpacking

**Why:** Expressive, declarative, avoids intermediate variables.

```python
first, *rest = [1, 2, 3, 4]          # first=1, rest=[2,3,4]
first, *_, last = [1, 2, 3, 4]       # first=1, last=4

# Dict merge (3.9+)
config = defaults | overrides         # new dict
config |= overrides                   # in-place

# List merge
combined = [*list1, *list2, *list3]
```

---

## 6. Comprehensions & generators

**Why:** Comprehensions are ~30% faster than equivalent append-loops (no method lookup overhead).
Generators avoid materializing the full list when you only iterate once.

```python
# List comp over append-loop
active_emails = [u.email for u in users if u.is_active]

# Dict comp
user_map = {u.id: u for u in users}

# Generator in aggregation — no intermediate list
total = sum(order.amount for order in orders)
has_admin = any(u.role == "admin" for u in users)
```

**Max 2 nesting levels.** 3+ levels -> break into steps or use `chain.from_iterable`.

**When explicit loops:** Side effects, complex logic, break/continue with non-trivial flow.

---

## 7. Default values & None handling

**Why:** Mutable defaults are Python's most common gotcha — the default object is shared across all calls.

```python
# BAD — list shared across ALL calls
def add_item(item, items=[]):
    items.append(item)
    return items

# GOOD — None sentinel
def add_item(item, items=None):
    if items is None:
        items = []
    items.append(item)
    return items
```

```python
# BAD — `or` treats 0/""/False as missing
timeout = config.get("timeout") or 30  # timeout=0 -> uses 30!

# GOOD
timeout = config.get("timeout")
if timeout is None:
    timeout = 30
```

**Choosing dict access:**
- `dict.get(key, default)` — read-only with default
- `dict.setdefault(key, []).append(item)` — get-or-insert atomically
- `defaultdict(list)` — auto-creates on missing key

---
