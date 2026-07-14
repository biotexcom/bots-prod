# Dev-cycle ledger — conveyor-2-core (ф4) · Execute stage · 2026-07-14

## Step ledger
- [x] Step 1 (Start · executing-plans): DONE — `superpowers:executing-plans` +
  `test-driven-development` loaded; plan read in full (1838 lines, 18 tasks, clarify log
  C1–C17); resume point verified via `git log` (no T-work done); baseline green
  6384 passed / 1 xfailed (commit `1245d126`).
- [x] Step 2 (Each task · TDD): DONE — 18 tasks RED→GREEN→REFACTOR, one green commit each:
  `6074f781`(T1) `94eaa055`(T2) `0aa3570a`(T3) `640270db`(T4) `4e63e9e1`(T5) `9eaf90a1`(T6)
  `f8391fb4`(T7) `ba6d1ca5`(T8) `9bd9773c`(T9) `346369ae`(T10) `ba2222a6`(T11) `50b907c5`(T12)
  `5f91a43e`(T13) `8e344846`(T14) `f4361eb1`(T15) `55f3aad3`(T16) `d4149644`(T17) `62faec33`(T18).
  Each new symbol has an EN docstring + name checked against the dry glossary; dry symbol shards
  regenerated per task.
- [x] Step 3 (Verify before done): DONE — full `pytest tests/` run FRESH+FULL before every green
  claim (unpiped); final suite 6506 passed / 1 xfailed, confirmed 3× clean (flake-free after the
  e2e_bot sink override). Every failure root-caused (systematic-debugging), never test-patched.
- [x] Step 4 (Checkpoint commits): DONE — one small single-purpose commit per green task
  (pre-authorized), pathspec-staged; the two dry-4 stray files kept out of every commit.
- [x] Step 5 (Divergence): DONE — 3 plan amendments committed BEFORE the code (`afde91ad`
  CaseHeader · `adaa08bb` send_media_group→T8 · `9e27a6e3` CaseHeader.checklist). One divergence
  recorded not amended: the DI blast radius is wider than the plan's BLAST-GREP gate counted —
  `LabSinkProvider`→`DoctorDispatchService` + `DoctorDispatchProvider`→`DoctorDispatcher` couple
  the potential graph to the doctor port, so every isolated container test that wires the sink /
  potential providers now supplies a mocked `DoctorDispatcher`/`DoctorDispatchService` (see the T14
  commit body + «⚠️ Owner — proposals» in the hand-off).
- [x] Step 6 (Self-audit + doc finalize): DONE — shift-left applied inline (mypy clean per task;
  narrow excepts throughout; the only two new `except Exception` are the doctor board bootstrap
  isolated-per-group + the sweep per-item boundary, both `logger.exception`, matching the lab
  precedents — audited legitimate). Doc skills invoked: `dev-system-spec` (CREATED
  `docs/system/apps/doctor/core.md`; UPDATED `apps/potential/track-b.md`, `apps/lab/intake.md`,
  `apps/lab/general-board.md` 👑, `apps/potential/events-catalog.md` + NEW
  `apps/doctor/logging-events.md` + `apps/potential/logging-events.md` at T17; registered the new
  `doctor` project in the docs-structure floor list) · `dev-manager-skill` (UPDATED
  `potential-track-b` + NEW `potential-track-b-conveyor` for the blue 🥼 line + close seatbelt with
  UZ verbatim from code; `potential-list` + `qa-report` stale 🤰🥚→👑/👶) · `dev-ai-brain` N/A —
  ф4 ships NO LLM surface (doctor brain = ф5); recorded skip.
- [x] Step 7 (Finish): DONE — this ledger; hand-off updated NEXT: Post-work; backlog row synced;
  commit pre-authorized. NOT merged/PR'd (Post-work owns that).
