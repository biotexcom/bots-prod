# Advisor history scoping (MED0 D5)

System reference for the role-scoped slice of the curator/advisor HISTORY + CURRENT
STATE blocks. Same source (`candidate_events`, current cycle); whose slice depends
on the scope.

## Files
- `potential/services/advisor_context.py` — `HistoryScope`, `_SCOPE_EVENTS`,
  `_render_state_for_scope`, `AdvisorContextBuilder.build_advisor_context`.

## HistoryScope
- `MANAGER` — everything; today's behaviour (the default → zero change).
- `DOCTOR` — medical only: analyses values/verdicts/treatment + his Q&A.
- `LAB` — ONLY its own uploads + its Q&A; NEVER routing / doctor decisions.

The reader (document_reader) gets NO history and never calls the builder.

## Event allow-lists
`_SCOPE_EVENTS` maps a scope to a `frozenset[EventType]`; a scope absent from the
dict (`MANAGER`) means no filter. Current sets (conduit events join as their
surfaces ship at LAB2 / MED-DOC):
- `DOCTOR` = {ANALYSIS_SUBMITTED, ANALYSIS_RESULT, ANALYSIS_DONOR_RESULT,
  CONTACT_REJECTED}.
- `LAB` = {ANALYSIS_SUBMITTED}.

The HISTORY filter runs AFTER the `_current_cycle` boundary (everything since the
latest `added_to_pipeline`).

## State slices
`_render_state_for_scope(card, scope)`: `MANAGER` calls the existing
`_render_current_state` verbatim (byte-identical to today). `LAB` renders only the
analyses stage. `DOCTOR` renders analyses + doctor-1st + treatment + doctor-2nd
(NO period/coke/money/DIF-flight).

## Invariant
`build_advisor_context(..., scope=HistoryScope.MANAGER)` is byte-identical to the
pre-MED0 output (the default and an explicit MANAGER both route to the unchanged
renderer + no event filter). This is the regression guarantee — the change is
additive.

## MED0 boundary
The scopes ship; only the MANAGER path is reached in prod. LAB/DOCTOR are consumed
at LAB2 / MED-DOC when those surfaces call the builder with their scope.

## Tests
`tests/potential/services/test_advisor_context.py` — MANAGER byte-identical, LAB
keeps only uploads, DOCTOR keeps medical & drops routing.
