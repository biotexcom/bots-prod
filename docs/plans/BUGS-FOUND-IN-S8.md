# Bugs Found During Phase S8 E2E Coverage

> **Cap (PM-S8-14):** if active xfails ≥ 5, halt new E2E test development and triage these first.

## Active xfails

| Bug ID | Test path | Observed | Expected | Root-cause hypothesis | Effort | Affected files |
|---|---|---|---|---|---|---|
| **bug-S8-01** | `tests/potential/scenarios/test_regression_S7uat.py::test_regression_text_not_blocked_in_waiting_input` | `ContentFilterMiddleware` returns the "Используйте кнопки меню" fallback when text is sent inside `VerdictTreatmentSG.waiting_input` | Handler reachable; LLM/manual prompt path engaged with the typed text | `ContentFilterMiddleware` rules dict probably doesn't include `VerdictTreatmentSG.waiting_input` in the allow-text set, OR the verdict_treatment router doesn't pass per-state rules. Discovered during S7 UAT 2026-04-26. | M | `libs/middleware/dialog/content_filter.py`, `potential/features/potential_pipeline/handlers/track_b/verdict_treatment_flow.py`, possibly `text_input_llm.py` flow constructor wiring |

## Resolved

(none yet)

---

## Process

1. When an E2E test fails:
   - **Quick fix (< 5 min, < 3 files)** → fix in the same commit as the test. Both go green.
   - **Big fix (architecture / > 5 files / ambiguous)** → mark `@pytest.mark.xfail(strict=True, reason="bug-S8-NN, see BUGS-FOUND-IN-S8.md")`, append entry above.
2. `strict=True` means the test goes RED the moment the bug is fixed — forces removal of the marker.
3. After S8 ships, this file is the agenda for the next bugfix phase (S9).
