Run ruff + mypy on changed Python files. Fix all issues.

## Scope

$ARGUMENTS — file, directory, or glob. If no argument — check files changed since last commit (`git diff --name-only HEAD -- '*.py'`).

## Steps

Run sequentially for each file in scope:

### 1. Ruff check + fix (CLI)

```bash
ruff check --fix <file>
ruff format <file>
```

Auto-fixes style, imports, simplifications. Report remaining unfixable errors.

### 2. Mypy type check (CLI)

```bash
uv run mypy apps libs main.py
```

Full-project scope, not per-file — see `.claude/rules/testing.md`'s mypy scope one-liner.
Report and fix type errors. Re-run mypy after fixes to confirm.

## Report Format

For each file:

```
### `path/to/file.py`

**Ruff:** N auto-fixed, M remaining
- file:line: unfixable error

**Mypy:** N errors
- file:line: error description

```

## Rules

1. Run ruff FIRST (auto-fixes formatting/imports), then mypy
2. Only .py files
3. Ruff fixes applied automatically (--fix + format)
4. Mypy errors — fix them, then re-check
5. Loop until both tools report clean
