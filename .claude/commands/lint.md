Run ruff + mypy + PyCharm diagnostics on changed Python files. Fix all issues.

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
mypy --ignore-missing-imports --no-error-summary <file>
```

Report and fix type errors. Re-run mypy after fixes to confirm.

### 3. PyCharm diagnostics (MCP)

Call `mcp__ide__getDiagnostics` with URI for each file. This catches what ruff/mypy miss:
- Unused variables and parameters
- Unused imports
- Duplicate code fragments
- Unresolved references
- Incorrect type usage in context
- Other PyCharm inspections

Fix all reported issues.

## Report Format

For each file:

```
### `path/to/file.py`

**Ruff:** N auto-fixed, M remaining
- file:line: unfixable error

**Mypy:** N errors
- file:line: error description

**PyCharm:** N diagnostics
- file:line: [severity] description
```

## Rules

1. Run ruff FIRST (auto-fixes formatting/imports), then mypy, then getDiagnostics
2. Only .py files
3. Ruff fixes applied automatically (--fix + format)
4. Mypy and PyCharm errors — fix them, then re-check
5. Loop until all three tools report clean
6. If a getDiagnostics issue conflicts with ruff/mypy — prefer ruff/mypy
