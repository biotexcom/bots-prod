Run test quality checks: property-based tests (hypothesis) + manual mutation analysis.

## Scope

$ARGUMENTS — file, directory, or description of what to check.
If no argument — check files changed in current session (`git diff --name-only`).

## Steps

### 1. Hypothesis: Property-Based Tests

Read `.claude/skills/writing-python/test-quality.md`.

For each service in scope:
1. Check if `tests/strategies.py` exists — create if not, following examples from `.claude/skills/writing-python/test-quality-examples.md`
2. Identify properties to test:
   - **Roundtrip:** serialize/deserialize cycles for Pydantic models
   - **Invariants:** business rules that must hold for ALL valid inputs
   - **Boundary validation:** service handles any valid input without crash
   - **Idempotence:** repeated operations produce same result
3. Write property-based tests in the corresponding `tests/services/` file
4. Run:
   ```bash
   pytest tests/services/ -k hypothesis --no-header -q
   ```
5. If hypothesis finds a failing example — fix the bug in production code (not the test)

### 2. Manual Mutation Analysis

mutmut is broken on Python 3.13. Instead, manually analyze key branches:

For each service in scope:
1. Read the service code and identify decision points: `if/else`, comparisons (`==`, `>`, `>=`), boolean returns, arithmetic (`+`/`-`)
2. For each decision point, mentally flip the condition or operator and check: would any existing test fail?
3. If no test would catch the flip — write a test that does
4. Focus on:
   - **Boundary mutations**: `>` → `>=`, `==` → `!=`
   - **Return value mutations**: `True` → `False`, `0` → `1`
   - **Operator mutations**: `+` → `-`, `and` → `or`
   - **Removed lines**: what if this line was deleted?

### 3. Verify

Run all tests for the scope to ensure nothing is broken:
```bash
pytest tests/services/ --no-header -q
```

## Report

```
## Test Quality: <scope>

### Hypothesis
- Properties tested: N
- Failures found: N (describe each)
- New tests written: list

### Manual Mutation Analysis
- Decision points analyzed: N
- Gaps found: N (describe each)
- New tests written: list

### Summary
Overall test quality: good / needs work / critical gaps found
```
