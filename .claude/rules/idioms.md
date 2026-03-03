# Python Idioms (3.13+)
Before writing or reviewing code style, read the skill:
- `~/.claude/skills/python-idioms/SKILL.md`
## CRITICAL
1. **Truthiness for emptiness** — `if items:` not `if len(items) > 0:`; `if x is not None:` when 0/""/False/[] are valid
2. **Guard clauses** — flat > nested; reject invalid states with early return/raise, max 2 nesting levels
3. **f-strings only** — no `%` formatting, no `.format()`; use `f"{var=}"` for debug output
## HIGH
4. **Walrus `:=`** — `while (chunk := f.read()):`, `if (m := re.search()):`, comprehension filter+transform
5. **EAFP over LBYL** — `getattr(obj, attr, default)` not `hasattr()`; `dict.get()` not `if key in d:`; try/except for file ops
6. **Comprehensions** — list/dict/set comp over append-loop; generator in `sum()/any()/all()`; max 2 nesting levels
7. **Loop idioms** — `enumerate()` not manual counter; `zip(strict=True)`; `batched()` for chunking; `pairwise()` for adjacent pairs
8. **No mutable defaults** — `def f(items=None):` not `def f(items=[]):`
## MEDIUM
9. **String idioms** — `"".join()` not `+=` in loop; `removeprefix()`/`removesuffix()` not slicing; `endswith(tuple)`
10. **Context managers** — `with` not try/finally; `suppress()` not try/except/pass
11. **operator module** — `attrgetter("name")` not `lambda x: x.name` in sort/map; `itemgetter(2)` for index access
12. **Pathlib** — `Path() / "sub"` not `os.path.join()`; `.read_text()` not `open()+read()+close()`
13. **Modern features** — `copy.replace()` for frozen dataclass copies; `TypeIs` over `TypeGuard`; `queue.shutdown()` over sentinel