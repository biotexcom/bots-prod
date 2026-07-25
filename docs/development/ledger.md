# Ledger — conveyor-2-fix-4 · Plan session (2026-07-25)

Stage: Plan for fix-4 «doctor delivery & cards» (`dev-plan`). Design already
exists (`docs/development/plans/2026-07-24-conveyor-2-fix-design.md`, ONE
design serves fix-1..fix-5) — this session goes straight to Plan per the
hand-off's `NEXT: Plan` line. Main checkout on `master`, no worktree needed
(single active session, no parallel work detected).

## Step ledger

- [x] Step 1: DONE — read the design doc in full (§4.0, §4.4, §4.6, §4.7) +
  every fix-4-relevant ledger entry in `others/acceptance/conveyor-2/
  conveyor-2-fix.md` (F2-08, F2-11, F2-55, F2-55-доп-2, F2-56, F2-57, F2-58,
  F2-59, F2-60, F2-62, F2-64, F2-65 read-only, F2-67, F2-68, F2-69) + every
  `.claude/rules/*.md` the design touches (already auto-loaded) + the full
  source of every file the plan ends up touching (`apps/doctor/**` in full,
  `libs/doctor_link/__init__.py`, `libs/telegram/board_card.py`, the
  potential-side fold/render files, `apps/lab/adapters/collected_set.py`).
  look-back: re-read `docs/system/apps/doctor/{core,verdict,observer,
  questions,logging-events}.md` and `docs/system/apps/lab/general-board.md`
  BEFORE touching any source file, per the hand-off's READ-FIRST list — this
  caught the F2-56/F2-59 "already shipped, only the render/gate half remains"
  pattern that a source-only read would have missed (the specs name exactly
  which half fix-1/fix-3 already closed).
- [x] Step 2: DONE — skill-checklist + audit trail. READ IN FULL: `python-
  idioms`, `error-handling-patterns`, `structured-logging`, `python-testing-
  strategies` (mandatory four) + `telegram-features`, `async-python-patterns`,
  `python-design-patterns`, `python-layered-architecture`, `postgres-
  patterns`, `test-quality` (by file-map — the phase touches handlers-
  adjacent services, Telegram album/file sends, a new pure module, and
  (ruled out) SQL). SKIPPED: `tighten-types`/`try-except` (Execute-time audit
  skills per §2's own carve-out, not Plan-reading skills). `dry`: read in
  full (SKILL.md + all 5 zone shards, mandatory per SKILL.md §4).
  look-back: re-checked `postgres-patterns` was genuinely N/A (not skipped
  out of laziness) by confirming — via `database.md` §20 and a fresh read of
  every new snapshot field in this plan — that all 12 items are additive
  jsonb, zero SQL migrations; the fresh-DB count test
  (`tests/libs/test_migrate_fresh_db.py:77`, `applied == 48`) is cited in the
  plan as the falsifiable proof of that claim, not just an assertion.
- [x] Step 3: DONE — best-solution + reuse study. External-API ledger (§4 of
  the plan): `aiogram.types.FSInputFile` (verified live —
  `uv run python3 -c "import inspect; from aiogram.types import FSInputFile;
  print(inspect.signature(FSInputFile.__init__))"` → `(self, path,
  filename=None, chunk_size=65536)`; `aiogram.__version__` = `3.29.1`) and
  `libs.storage.blob.BlobStore` (Protocol, read from source — no live probe
  needed, it is 100% internal code already exercised by the file this plan
  extends). No new external library entered the graph — `context7` was not
  invoked (no NEW SDK/library, the trigger condition never fired). Reuse
  catalog: all 6 `dry` shards read (Step 2); nearest-component ledger
  written per new concept in the plan's §1.1 (`board_card` for layout —
  EXISTS, wired not rebuilt; crosscheck + twin-card-recreate — NONE, build
  new, confirmed by a FRESH reuse-probe run this session with its exact
  output quoted in the plan (`uv run python -m tooling.dry.probe.reuse_probe
  "crosscheck anketa passport age mismatch validator discrepancy warning,
  twin card board topic recreate lost copy resync"`)).
  look-back: re-ran the reuse probe for the 2 concepts the design's OWN probe
  report did not name (crosscheck, twin-card recreate) rather than assuming
  the design's probe already covered fix-4's concepts — it did not (the
  design's probe query targeted fix-1's rails concepts only), which is
  exactly the gap the dry MANDATORY re-run rule exists to catch.
- [x] Step 4: DONE — re-reviewed the design for completeness. Closed 8
  ambiguities in the Clarify log (§3 of the plan) via engineering judgment
  grounded in the codebase (never asked the owner — Plan asks nobody, per
  standing feedback `feedback_plan_stage_no_questions`); every closure cites
  its basis (a design quote, a code precedent, or a grep result), not a bare
  assertion.
  look-back: re-checked the feature's own specs (`verdict.md`, `questions.md`,
  `observer.md`) for "what did we miss" — found that F2-59's mechanical belt
  was ALREADY fully shipped (fix-1), narrowing fix-4's actual F2-59 duty to
  the display half only; a source-only read without the spec cross-check
  would have re-planned already-shipped work.
- [x] Step 5: DONE — wrote the plan,
  `docs/development/plans/2026-07-24-conveyor-2-fix-4-plan.md` (1944+ lines):
  context briefing, norms, clarify log, external-API ledger, 15-task graph
  with full TDD steps (RED command + expected outcome, GREEN change, DoD,
  logging, risk/rollback) covering all 12 ledger items, a spec-coverage map,
  and the R1-mandated case-bank duties section (confirmed both duties are
  already discharged by existing case-bank text + this plan's own drift-lock
  exemptions — no new case-bank prose owed).
  look-back: verified the plan names EVERY test file's exact path (existing
  vs to-be-created) rather than a generic "add tests" — the one genuinely
  new test file (`test_card_ops.py`, Task 7) is explicitly marked as such,
  not left ambiguous.
- [x] Step 6: DONE — self-verify gate (§6, all 16 items), run with fresh
  eyes in main context (no subagent). **Found and fixed 4 real defects
  during this pass, not zero** — recorded honestly, not smoothed over:
  (1) `compute_doctor_1st.py`'s guard-condition line cited as 116, actually
  110 (PATH-PIN); (2) `delivery.py`'s video-order line cited as 109, actually
  110 (PATH-PIN); (3) `plan_hint_texts` has 3 call sites, not 2 —
  `formatting.py:122` (`plan_hint_for_row`) was missed on the first pass
  (BLAST-GREP); (4) `board_caption`'s planned signature change would have
  silently broken `_question_caption` (a 5th call site) and `record_round`'s
  planned new required param would have broken 8 existing test call sites —
  both redesigned with explicit backward-compatible defaults (BLAST-GREP).
  Also added the missing Spec-coverage map section (COMPLETENESS/structural
  gap, not a factual error) and fixed one placeholder-shaped pseudocode line
  in a Task 1 test snippet (`<the caption passed to ...>` → a concrete
  `AsyncMock.call_args` capture), closing a No-Placeholders violation.
  look-back: this WAS the re-check — the whole point of Step 6 is verifying
  Steps 1-5's claims against the actual repo rather than trusting them; the
  4 defects above are exactly what a genuine (not rubber-stamped) gate looks
  like. Appended the `## Self-verify (gate — Plan)` block with all 16 items
  PASS/N/A + proof, per the `require-selfverify.sh` hook's contract.
- [x] Step 7: DONE — this ledger.
  look-back: confirmed `docs/development/ledger.md` pre-existed with STALE
  fix-3 Post-work content (that phase's own ledger, left uncleaned — a
  self-heal-worthy observation, journaled below rather than silently
  overwritten without a trace) — overwritten with this phase's own record,
  per dev-plan §8's "write" instruction (ledger.md is a per-stage working
  document, not an append-only log across phases, mirroring hand-off's own
  per-phase ephemerality).
- [x] Step 8: DONE — hand-off updated to `NEXT: Execute`, backlog row
  updated, commit made (see commit sha in the phase hand-off).
  look-back: verified the hand-off's Checklist/GOTCHAS/NOT-DONE sections
  carry forward every open item this plan could not close (F2-58 checks 4/5
  and the possible check-1/anketa-digest NOT DONE branches, Task 10's
  regression-vs-fix ambiguity) so Execute inherits them explicitly instead
  of re-discovering them.

## Self-heal observation (journaled to the selfheal DB — Tier 3, out of this
session's 1-on-the-spot budget)

`docs/development/ledger.md` from fix-3's Post-work (2026-07-25) was still
present at this session's start instead of being cleared — process.md names
plan/hand-off/backlog-row as the EPHEMERAL-at-Post-work set but does not
explicitly include `ledger.md`, so this is a rule ambiguity (selfheal ruler
#3, naked promise) rather than a clear violation. Proposed fix (not applied —
Tier 3, propose-only per this session's repair budget): add `ledger.md` to
process.md's "Lifecycle" bullet's ephemeral-file list, OR have `dev-post-work`
explicitly clear it in the same commit that deletes the phase's plan/hand-off.
Journaled: `uv run python -m tooling.selfheal.journal --trigger rule-gap
--class ledger-ephemerality-gap` → **repair 178**. Surfaced to the owner in
this session's final chat message.
