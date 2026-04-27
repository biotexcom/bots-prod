# Bugs Found During Phase S8 E2E Coverage

> **Cap (PM-S8-14):** if active xfails ≥ 5, halt new E2E test development and triage these first.

## Active xfails

| Bug ID | Test path | Observed | Expected | Root-cause hypothesis | Effort | Affected files |
|---|---|---|---|---|---|---|
| _(none)_ |  |  |  |  |  |  |

## Resolved

| Bug ID | Closed by | Phase | Notes |
|---|---|---|---|
| **bug-S8-01** | 97d53c2 | S9 | ContentFilterMiddleware refactored to single global instance with feature-registered rules. Test `test_regression_text_not_blocked_in_waiting_input` flipped from xfail to pass in Task 10 of `docs/plans/2026-04-27-phase-s9.md`. |

---

## Process

1. When an E2E test fails:
   - **Quick fix (< 5 min, < 3 files)** → fix in the same commit as the test. Both go green.
   - **Big fix (architecture / > 5 files / ambiguous)** → mark `@pytest.mark.xfail(strict=True, reason="bug-S8-NN, see BUGS-FOUND-IN-S8.md")`, append entry above.
2. `strict=True` means the test goes RED the moment the bug is fixed — forces removal of the marker.
3. After S8 ships, this file is the agenda for the next bugfix phase (S9).
