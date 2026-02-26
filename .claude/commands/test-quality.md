Run test quality checks: property-based tests (hypothesis) + mutation testing (mutmut).

## Scope

$ARGUMENTS — file, directory, or description of what to check.
If no argument — check files changed in current session (`git diff --name-only`).

## Steps

### 1. Hypothesis: Property-Based Tests

Read skill `~/.claude/skills/test-quality/SKILL.md`.

For each service in scope:
1. Check if `tests/strategies.py` exists — create if not, following examples from `~/.claude/skills/test-quality/references/examples.md`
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

### 2. Mutmut: Mutation Testing

For each service in scope:
1. Run mutation testing:
   ```bash
   mutmut run --paths-to-mutate <service_file> --tests-dir tests/services/
   ```
2. Check results:
   ```bash
   mutmut results
   ```
3. For each survived mutant:
   - `mutmut show <id>` — understand what was mutated
   - Decide: is it an equivalent mutant (semantically same) or a real gap?
   - If real gap — write a test that kills it
4. Re-run until mutation score >= 80%

### 3. Iterate

If new tests were written in step 2, re-run hypothesis to ensure they don't conflict:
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

### Mutmut
- Mutants total: N
- Killed: N
- Survived: N (score X%)
- Equivalent (skipped): N
- New tests to kill survivors: list

### Summary
Overall test quality: good / needs work / critical gaps found
```
