Python idioms audit: anti-patterns, non-idiomatic code, missing modern Python 3.13+ features.

## Scope

$ARGUMENTS — file, directory, or description of what to check.

If no argument — scan all production Python files (`call_bot/**/*.py`), excluding `tests/`.

## Preparation

Read skill `~/.claude/skills/python-idioms/SKILL.md` before starting — use as the checklist.

## Steps

For each Python file in scope, check sequentially:

### 1. Truthiness & None handling

- `if len(x) > 0:` / `if len(x) == 0:` → `if x:` / `if not x:`
- `if x:` where 0/""/False are valid values → `if x is not None:`
- `x or default` where 0/""/False are valid → explicit `if x is None:` check
- Mutable default arguments (`def f(items=[])`) → `None` sentinel

### 2. Guard clauses

- 3+ levels of nested if/else → flatten with early return/raise
- Nested validation → guard clauses at top of function

### 3. Walrus operator opportunities

- `while True: x = f(); if not x: break` → `while (x := f()):`
- `m = re.search(); if m:` → `if (m := re.search()):`
- `[transform(x) for x in data if transform(x)]` → walrus in comprehension

### 4. EAFP vs LBYL

- `if hasattr(obj, attr): obj.attr` → `getattr(obj, attr, default)`
- `if key in dict: dict[key]` → `dict.get(key, default)`
- `if os.path.exists(f): open(f)` → try/except FileNotFoundError

### 5. Comprehensions & generators

- Append-loop → list/dict/set comprehension
- `sum([x for x in ...])` → `sum(x for x in ...)` (generator, no list)
- Loop + flag for any/all → `any()` / `all()` with generator

### 6. Loop idioms

- Manual counter `i = 0; i += 1` → `enumerate()`
- `zip()` without `strict=True` where lengths must match
- `range(len(x))` → `enumerate(x)`
- Manual chunking `items[i:i+n]` → `itertools.batched()`
- Adjacent pair loop → `itertools.pairwise()`

### 7. String idioms

- `%` or `.format()` → f-string
- String concatenation in loop → `"".join()`
- Manual prefix/suffix removal → `removeprefix()` / `removesuffix()`
- Multiple `== ` checks → `startswith()` / `endswith()` with tuple

### 8. Context managers

- `try/finally: close()` → `with` statement
- `try/except: pass` for cleanup → `contextlib.suppress()`

### 9. Modern Python 3.13+ features

- `dataclass(frozen=True)` copy-and-modify → `copy.replace()`
- `TypeGuard` → `TypeIs`
- Poison pill sentinel → `queue.shutdown()`

### 10. Anti-idioms

- `type(x) == T` → `isinstance(x, T)`
- `except:` or `except Exception: pass` → specific exception + handling
- `if x == True:` / `if x == False:` → `if x:` / `if not x:`
- `for key in d.keys():` → `for key in d:`
- `global` / `nonlocal` abuse → class or return value

### 11. operator/functools/pathlib

- `lambda x: x.attr` in sort → `operator.attrgetter()`
- `os.path.join()` → `Path() / ...`
- Missing `@cache` / `@lru_cache` on pure repeated calls
- `functools.singledispatch` opportunity for type-based dispatch

## Report Format

For each file with findings:

```
### `path/to/file.py`

**Truthiness/None:** N findings
- line X: description → fix

**Guard clauses:** N findings
- line X: nested N levels → flatten

**Walrus:** N opportunities
- line X: description → fix

**EAFP/LBYL:** N findings
- line X: description → fix

**Comprehensions:** N findings
- line X: description → fix

**Loops:** N findings
- line X: description → fix

**Strings:** N findings
- line X: description → fix

**Context managers:** N findings
- line X: description → fix

**Modern features:** N opportunities
- line X: description → fix

**Anti-idioms:** N findings
- line X: description → fix

**operator/functools/pathlib:** N findings
- line X: description → fix
```

## Rules

1. Read the skill FIRST, then analyze files
2. Only `.py` files, skip `tests/`
3. Show report, DON'T apply fixes automatically
4. After report, ask: "Apply fixes?"
5. Focus on real improvements — don't flag code that's already clear
6. If no findings — say "No idiom issues found"
