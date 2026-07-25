# Ledger — conveyor-2-fix · Post-work session for fix-2 (2026-07-25)

Stage: Post-work for fix-2 «group dialog». Ran the strict sequential gate over the phase
range `5f02654b..8d593424` (Execute T1–T16 + 10 plan amendments), fixed everything the
gates and the 6-reviewer fan-out surfaced (commits `c9100de4` + `56935109`), closed the
phase and seeded fix-3.

## Step ledger
- [x] Step 0: DONE — verify-gate: `pytest tests/` → 7774 passed / 2 skipped / 1 xfailed
  (matches the hand-off's claim exactly). Anti-reward-hacking read of the test diff
  (`git diff --stat 5f02654b..8d593424 -- tests/` — 29 files): every deletion maps to a
  RETIRED behaviour (delete-at-press, ✏️/◀, `record_album_msg_ids`), each re-pinned by a
  source-grep guard (`test_edit_and_cancel_handlers_are_gone` ×2); the only allowlist
  change SHRANK (`_UZ_TEST_ALLOWLIST` lost the dead lab template). No weakened asserts.
  look-back: did I read the deletions with judgment, not just counts — yes; the strip
  replacements assert `delete_messages.assert_not_awaited()` + the edit, which is STRONGER
  than the old delete asserts.
- [x] Step 1: DONE — /lint: `ruff check` clean on the 54 changed files after formatting 4
  that missed the formatter (net −9 lines; repo has 42-file pre-existing format drift —
  38 out of scope); mypy canonical scope `apps libs main.py db` → «no issues in 633 files».
  The `await_args` union-attr pattern in test files is repo convention (61 files, 46
  untouched by the phase) — tests are outside the strict-mypy gate.
  look-back: I verified the mypy SCOPE claim (633-file run) instead of trusting the
  ledger's «630 clean» — the number drifted but the truth held.
- [x] Step 2: DONE — conditional gates. /db-audit TRIGGERED (SQL deleted in
  `observer_proposals.py`) → clean: no migrations touched, no new production SQL, zero
  dangling callers, `album_msg_ids` retirement follows database.md §20 (reader fallback
  kept). /mock-sync TRIGGERED → clean: aiogram 3.29.1 pinned=installed;
  `test_api_parity_drift.py` (greps apps+libs `bot.*` → routed) 1 passed. /e2e TRIGGERED →
  69 scenario tests fresh-green; the confirm journey runs through the real
  `test_two_writers…` E2E (proven live: it went red at T8 and forced a plan amendment).
  /perf NOT triggered (no hot path — per-message Telegram/LLM-bound flows). Doc-template
  re-verify TRIGGERED → every T15-cited symbol re-grepped (3 misses were all marked
  RETIRED in prose — honest); FIXED 3 stale lab-registry rows + 1 stale docstring
  (delete-at-press era) in `c9100de4`.
  look-back: the symbol re-grep found rot the Execute gate missed because the LAB registry
  was synced by pointer, not re-read — carried into the fix-3 seed as a HABIT.
- [x] Step 3: DONE — dry gate `./tooling/dry/check.sh` → GREEN (twice: before + after card
  fixes). delta read: 0 new undocumented symbols (fix-2 modules shipped with docstrings +
  cards at Execute); probe cross-check recorded HIT (`kpi record hit` → runs 46 · hits 10
  · misses 1); hatches 0 (was 0, +0) → no owner proposal owed; do-or-drop: the single
  `### dry` row is 1 day old → keep. Post-work fixes: 3 drifted cards corrected
  (observer_proposals/observer_protocols/brain_markers — retired album bookkeeping,
  `[[REPLY:#id]]`, F2-06), 7 phase-touched cards restamped; stale 12 → 5 (all remaining
  predate fix-2).
  look-back: what did I do twice — card restamps (8bc0ad34 → 56935109) because I stamped
  before the step-6 code fixes; noted in the fix-3 seed.
- [x] Step 4: DONE — /test-quality: 41 property/unit tests green across the 5 pure-logic
  modules; manual mutation sweep of every phase decision point found ONE survivor —
  `resolve_confirm_files`' degrade branch — killed with 2 new tests and PROVEN
  (mutant applied → red → restored → green, in `c9100de4`).
  look-back: the sweep used the log-event grep (`brain_dialog_confirm_files_failed` in
  tests → zero hits) to FIND the survivor — cheaper than mutmut and it worked.
- [x] Step 5: DONE — /audit: radon C-ranks (GroupSender `_execute` 15 / `stop` 11)
  byte-identical BEFORE the phase (compared against `5f02654b` extraction) — pre-existing,
  size-ratcheted; vulture hits = Protocol keyword params (false positives); bandit B608 ×7
  = the sanctioned `_TOPIC_WHERE` constant-fragment pattern, none phase-added; phase-added
  try/except all correctly scoped (the one broad catch is the documented degrade seam,
  now test-pinned); `pip-audit` → no known vulnerabilities; `gitleaks` over
  `c198b587^..HEAD` (31 commits) → no leaks.
  look-back: I checked whether the C-ranks were the PHASE's doing before recording them —
  they were not; no false debt assigned.
- [x] Step 6: DONE — reviewer fan-out: 6 agents on the phase range (all `sonnet` per
  agent-models.md; mutators in worktrees with `PG_TEST_NS`; read-only in the shared tree;
  zero `agent-*` copies remain — `git worktree list` = main only). Yield: 1 CONFIRMED
  LIVE BUG (restore attached the blue confirm to buttonless CLARIFY questions + the press
  on it ran ungated — fixed via `KEYBOARD_KINDS` + both press-gate refusals), 1 real race
  (press-strip outside the topic lock vs a turn's restore — fixed with an under-lock
  re-strip after the fate write, proven by an interleaved-race test), 6 silent-failure
  fixes (log truthfulness at 3 strip sites · task-supervision done-callback ·
  success-log placement · lift/restore severity split), 16 stale comments synced, 1
  drift-lock added (`_DECISION_KINDS`), 2 mutation-proven coverage gaps closed (lab
  runner lift/restore wiring · restore BadRequest degrade), 4 simplifications applied.
  Push-backs/deferrals recorded with reasons: album partial-failure idempotency → fix-4
  slot (in the fix-3 seed); cross-batch `[[REPLY]]` assertion → transitively covered by
  two existing tests; `_confirm_gate` tuple→dataclass → opportunity, not a regression.
  All in `56935109`.
  look-back: did I average reviewers into a vote — no; each finding was re-verified in
  code before any edit (the CLARIFY bug chain was walked end-to-end: repo → hook → gate).
- [x] Step 7: DONE — final verify: `pytest tests/` → 7803 passed / 2 skipped / 1 xfailed
  (+29 vs step 0: the new tests + a parallel session's); ruff «All checks passed» + mypy
  «no issues in 12 source files» on every post-work-modified file; dry gate GREEN fresh.
  look-back: a PARALLEL session committed `28c1e133` (selfheal) mid-stage and left
  `tests/tooling/selfheal/test_packages.py` modified — my commits name files explicitly
  and never touched it.
- [x] Step 8: DONE — post-work fixes committed: `c9100de4` (steps 1–5: format, doc-sync,
  card restamps, degrade-branch killers) + `56935109` (step 6: reviewer findings). Both
  messages carry the full what/why; no `.env`/secrets.
  look-back: two commits instead of one was deliberate — step 6's dispatch rule requires
  committing steps 1–5 BEFORE the fan-out so worktree agents branch from clean HEAD.
- [x] Step 9: DONE — citation-sweep: plan+hand-off → 2 hits (backlog row = the deleted row
  itself; `ledger.md:4` = rewritten this step); 0 external repoints needed, nothing in
  owner-governed files. Deleted `2026-07-24-conveyor-2-fix-2-plan.md` +
  `handoff/conveyor-2-fix-2.md` + the backlog row (the DESIGN survives — fix-3..5 pending).
  Orphan sweep: every plans/+handoff/ file backlog-referenced (script sweep → zero
  hits). Worktree-branch sweep: `worktree-agent-ad79a6d45b61d2c6d` was fully merged
  (pointed at `c9100de4`) → deleted; the other agent's worktree auto-cleaned (unchanged).
  Seeded `handoff/conveyor-2-fix-3.md` from design §4.3/§4.6 + backlog row (NEXT: Plan);
  backlog row synced. journaled selfheal observations this session: 0 — honest zero (all
  fixes were in-cycle Post-work deliverables; no estate instruction tripped).
  look-back: the fix-3 seed carries BOTH new deferrals (album idempotency → fix-4) and
  both process HABITs (per-task doc-sync + era-marker grep; single restamp pass) — nothing
  lives only in this session's memory.
