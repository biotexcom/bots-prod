Write tests for the specified code, run them, and fix failures.

## Scope

$ARGUMENTS — file, directory, or description of what to test.

## Step 1: Determine Test Type

Based on the source file path, determine which tests to write:

| Source file | Test type | Test location | Mocks |
|-------------|-----------|--------------|-------|
| `services/*.py` | Unit | `tests/services/` | All repos, time |
| `workers/tasks/*.py` | Unit | `tests/workers/` | All repos, time, bot |
| `handlers/**/*.py` | Integration | `tests/handlers/` | Repos, services (MockTelegramBot) |
| `repositories/*.py` | Integration | `tests/repositories/` | Nothing (real DB) |
| Full flow | E2E scenario | `tests/scenarios/` | Only Gemini |

Read `.claude/rules/testing.md` for patterns of each type.

## Step 2: Study Existing Tests

1. Check if a test file already exists for this module
2. If yes — read it, understand the pattern, add missing tests
3. If no — find the closest similar test file as a template

## Step 3: Write Tests

Follow rules from `.claude/rules/testing.md`:
- One test = one assertion
- `test_<action>_<expected_result>`
- Factories over copy-paste
- `AsyncMock(spec=RealClass)`
- Required cases: happy path, edge cases, error handling
- **xdist**: DB test files (repos, scenarios, db_smoke) MUST have `pytestmark = pytest.mark.xdist_group("db")` at module level

## Step 4: Run Tests

Determine run mode by test file location:

All tests run via xdist (`-n auto --dist loadgroup` configured in pyproject.toml).
DB tests are grouped into one worker via `xdist_group("db")` marker — no need for `-n 0`.

```bash
pytest tests/services/test_<name>.py -x -v
pytest tests/repositories/test_<name>.py -x -v
pytest tests/scenarios/test_<name>.py -x -v
pytest tests/handlers/test_<name>.py -x -v
```

## Step 5: Fix Failing Tests

If tests fail:
1. Read the error
2. Determine cause: bug in test or bug in code
3. Fix the test (not the code!) — if test is incorrectly written
4. If bug in production code — report it, DON'T fix silently
5. Re-run only the failed tests
6. Repeat until all green

## Step 6: Report

```
Tests for: <what was tested>
Type: <unit/integration/e2e>
Run mode: <parallel/sequential>
Written: N tests
Result: all green / N failed → fixed
```
