# Try/except analysis checklist

## Contents

- [1. Is try/except the right mechanism?](#1-is-tryexcept-the-right-mechanism)
- [2. Is the try block minimally scoped?](#2-is-the-try-block-minimally-scoped)
- [3. Is the except clause too broad?](#3-is-the-except-clause-too-broad)
- [4. Does the handler mask failure?](#4-does-the-handler-mask-failure)
- [5. Are there nested try/except blocks?](#5-are-there-nested-tryexcept-blocks)

## Analysis Checklist

Work through these checks for every `try/except` block, in order.

### 1. Is try/except the right mechanism?

Try/except is appropriate in two situations:

**A. External state you cannot check in advance.** The operation interacts with
something outside your process where a precondition check would be unreliable
(TOCTOU races) or impossible:

- Filesystem access (`open()`, `path.read_text()`, `os.stat()`)
- Network calls (`requests.get()`, `socket.connect()`, `urllib.urlopen()`)
- Database operations
- Subprocess execution

**B. Functions whose API does validation as parsing.** Many functions have no
cheap way to check whether the input is valid — the only way to find out is to
attempt the operation. The function's exception **is** its validation API, and
try/except is the intended usage:

- `json.loads(text)` — you can't check whether a string is valid JSON without
  parsing it. Catching `json.JSONDecodeError` is correct.
- `datetime.strptime(s, fmt)` — you can't check whether a string matches a
  date format without parsing it. Catching `ValueError` is correct.
- `int(s)` / `float(s)` on external input — regex validation is fragile and
  duplicates the parser's logic. Catching `ValueError` is correct.
- `pydantic.BaseModel.model_validate(data)` — the whole point is
  validate-by-parsing. Catching `ValidationError` is correct.
- `ipaddress.ip_address(s)`, `uuid.UUID(s)`, `re.compile(pattern)` — same
  principle: the constructor **is** the validator.

The key distinction: these functions raise **their own domain-specific
exceptions** (or `ValueError` as a documented part of their API). This is
fundamentally different from catching `KeyError` on a dict lookup, where the
exception is a generic signal that something is missing and could come from
anywhere in the call stack.

Even when try/except is the right mechanism, the try block must still be
**tightly scoped** — contain only the parsing/external call, not surrounding
logic. The by-catch risk is lower (a `json.JSONDecodeError` is unlikely to come
from unrelated code) but not zero, and a tight block makes the intent clear.

**Try/except is not appropriate** for conditions over local values where a
simple check suffices:

| Instead of catching...     | Use this check instead          |
|----------------------------|---------------------------------|
| `KeyError` on `d[key]`    | `if key in d:` or `d.get(key)`  |
| `AttributeError` on `x.y` | `if hasattr(x, "y"):` or check the type |
| `IndexError` on `lst[i]`  | `if i < len(lst):`              |
| `TypeError` on an operation | check the type or use an overload |

These built-in exceptions are **generic** — they can be raised by any code at
any depth. Catching them creates by-catch risk: the `except KeyError` intended
for a dict lookup might catch a `KeyError` raised five function calls deep in a
completely unrelated operation, silently masking a real bug.

The question to ask is: **does the function I'm calling document this exception
as part of its interface, or am I catching a side effect of something going
wrong?** If `json.loads` raises `JSONDecodeError`, that's its API telling you
the input was invalid. If `prepare_query()` raises `KeyError`, that's a bug.

### 2. Is the try block minimally scoped?

The try block should contain **only the operation that can raise the expected
exception** — nothing more. Every additional statement is a potential source of
by-catch.

**What to look for:**

- **Setup statements before the risky operation.** Variable assignments,
  transformations, or function calls that appear before the line that actually
  interacts with external state. Move them above the `try`.

- **Processing after the risky operation.** Code that uses the result of the
  risky operation but can't itself raise the caught exception type. Move it
  after the try/except (or into an `else` block).

- **Multiple independent risky operations.** If the try block contains two
  unrelated operations that might both raise (e.g. opening a file and then
  parsing it), consider splitting into two try/except blocks so each has its
  own error handling.

**Example — too wide:**

```python
# Bad: the entire block is wrapped. prepare_query() and process_rows()
# could raise KeyError from internal bugs, silently caught.
try:
    query = prepare_query(params)
    conn = db.connect(host)
    rows = conn.execute(query)
    result = process_rows(rows)
except (ConnectionError, KeyError):
    result = default_result()
```

```python
# Good: only the operation that involves external state is in the try.
query = prepare_query(params)
try:
    conn = db.connect(host)
    rows = conn.execute(query)
except ConnectionError:
    result = default_result()
else:
    result = process_rows(rows)
```

Note that `KeyError` was also removed from the except clause — it was there
to catch errors from `prepare_query()`, which is a local logic function that
should not have its errors silenced.

### 3. Is the except clause too broad?

Check what exception types are caught. Rank them from most to least dangerous:

1. **Bare `except:`** — catches everything including `SystemExit`,
   `KeyboardInterrupt`, and `GeneratorExit`. Almost never correct.
2. **`except Exception:`** — catches all standard exceptions. Appropriate only
   at top-level entry points (CLI main, web request handlers, task runners)
   where you genuinely need a catch-all to log and continue. Anywhere else,
   it silences bugs.
3. **`except (ExcA, ExcB, ExcC):`** with a long tuple — the more types you
   catch, the more by-catch risk. Each type should have a clear justification
   tied to a specific operation in the try block.
4. **`except SpecificError:`** — good, but verify it's the right specific
   error for the operation in the try block.

For each caught exception type, ask: "Which exact line in the try block can
raise this, and is there another line that might also raise it unintentionally?"

### 4. Does the handler mask failure?

Look at what happens in the except block:

- **`pass`** — the error is completely swallowed. Is the caller aware that this
  operation can silently fail?
- **Returns a default value** — the caller can't distinguish success from
  failure. Is this intentional and documented?
- **Logs and continues** — better than `pass`, but still silences the error
  for the caller. Check whether the log message includes enough context to
  debug.
- **Re-raises or raises a different exception** — usually fine, but check that
  the replacement exception preserves the original context (`raise X from e`).
- **Retries** — check that there's a limit and a backoff, and that the retry
  makes sense for the exception type.

### 5. Are there nested try/except blocks?

Nested try/except is not inherently wrong, but it often signals that the outer
block is too wide. Check whether the inner try/except could be moved out, or
whether the whole structure could be simplified.
