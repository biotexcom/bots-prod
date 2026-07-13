# Dev-cycle ledger — conveyor-2-lab-enrich (ф3) · Design stage · 2026-07-13

Design doc: `docs/development/plans/2026-07-13-conveyor-2-lab-enrich-design.md`. NOT deployed.

## Step ledger
- [x] Step 1: DONE — Triage: NON-TRIVIAL (data-model + panels + manager render + blood hook + 4 capture carry-ins) → full chain.
- [x] Step 2: DONE — Appetite: ~a day; internal-only phase, Discover capped to a hand-read of the ф1 lab spine + the parent slice.
- [x] Step 3: DONE — Discover. External-dependency checks: NONE load-bearing — ф3 is internal (doctor delivery/vision are ф4/ф7). Confirmed NO DB migration: `Slot`/`Deviation` additive JSONB (database.md §20), `contacts.blood_type` + `candidate_events` already exist (verified in code, not memory). Codebase read by hand (100%): `snapshot.py`, `slotting.py`, `panels.py`, `mcp_tools.py`, `lab_intake_service.py` (`record`/`_report_collected`), `render.py`, `lab_sink.py` + `libs/lab_link`, the deviation path (`compute_analyses`/`analyses_state`/`analysis_templates`/`track_b_analyses_line`), `BloodType`/`_blood_type_display`, capture (`recorder.py`/`model.py`), `brain_dialog.py`, carry-in blast radius (`leave_claude_surface`/`close_for`/`drain_pending_streams`/`test_dialog_id_drift`), lab-operator brain + `read_file`. Key facts re-verified at source: `Deviation` numeric-only (`analyses_state.py:14`); sink is a reverse Protocol port (`libs/lab_link/__init__.py:59`); blood_type rendered `formatting.py:294`; `registry_key=(surface,dialog_key)` (`model.py:92`). Reuse gate: `dry` skill + `reuse_probe` run (0 duplicate families in-area). Reuse verdict: **extend** — no new module, no migration.
- [x] Step 4: DONE — Define: §1 (context + drivers + success + out-of-scope).
- [x] Step 5: DONE — Clarify: forks №1/№2/№4 raised + owner-resolved (Variant A / confidence gate / additive-only; #4 de-scoped, not on prod).
- [x] Step 6: DONE — Brainstorm: Variant A vs B (finding carrier), explicit `afc_present` flag vs string-matching — single-dominant-criterion, no matrix.
- [x] Step 7: DONE — Decide: §2 (reuse verdict + resolved forks + rejected alternatives with reasons).
- [x] Step 8: DONE — Grill: `pre-mortem` design-grill (6 fragilities → §5) + red-team/inversion; mitigations (slot-id constants + drift-lock; single close-key source from `capture_meta`).
- [x] Step 9: DONE — Wrote the design doc (§1–§7 + brain draft §4.7 + `## New components/concepts` probe section + Reuse verdict line).
- [x] Step 10: DONE — Self-review (§6): duplication/bottlenecks/ambiguity/contradiction/scope/edge-cases checked; slot-id-constants assumption promoted to §5.1.
- [x] Step 11: DONE — Presented to owner; approved ("stake your reputation on it", "don't ask"); ledger written; hand-off → NEXT: Plan; committed.
