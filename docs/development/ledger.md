# Ledger — conveyor-2-fix-6 · Post-work session (2026-07-28, Fable 5, worktree `fix-6-postwork`)

Stage: Post-work for fix-6 «brain repair, conveyors 1+2» (`dev-post-work`), run in the
worktree because the main checkout is claimed by a live parallel session (ф5а). This file
REPLACES the Execute-session ledger (per-session artefact; that copy lives in `git log`,
commit `63b0c02d2`'s parent chain).

## Step ledger

- [x] Step 0 (verify-gate): DONE — full `pytest tests/` fresh: 8149 passed / 2 skipped /
  1 xfailed, exit 0. Anti-reward-hacking read over the 19 phase commits: 4 deleted test
  functions all retirements (donor_answer ×3 per T5b owner order; english lock REPLACED by
  a stronger pair incl. the new shared-rules lock), 5 deleted asserts all behaviour
  retirements with stronger replacements, +85 asserts net. look-back: I checked the deleted
  english-lock name had a same-name replacement rather than trusting the count — it did,
  plus a second new lock.
- [x] Step 1 (/lint): DONE — ruff --fix (2 import-order fixes) + format + mypy over all 47
  phase-changed py files; ALSO fixed the 2 documented pre-existing mypy union-attr errors
  in `test_lab_dialog.py` (37/37 green after). look-back: the "pre-existing, not mine"
  label was true but the fix was two asserts — cheaper to close than to keep documenting.
- [x] Step 2 (conditional gates): DONE — /db-audit NOT triggered (zero db/repo/SQL files),
  /mock-sync NOT triggered (zero new bot.* calls / registrations), /perf NOT triggered
  (belt runs once per LLM reply), /e2e TRIGGERED (reschedule flows changed) → coverage
  verified: the reason journey rides `test_doctor_reschedule_e2e.py` (green), refusal is
  tool-level by design (LLM mocked, testing.md §25), belt proven by unit+live probes.
  Doc-template gates TRIGGERED → all three harden templates read IN FULL, gates run with
  fresh greps: 42/42 file::symbol citations resolve; found + fixed 20 stale lines across
  8 specs — dead `reschedule_treatment` still listed as a writer (track-b.md, plus the
  never-existing `reschedule_analyses` name), `donor_answer` presented as live
  (observer.md §F2-06 → RETIRED rewrite), the 2026-07-27 Opus-everywhere flip unswept in
  6 files (surfaces.md ×3 rows + lab common_paths, intake.md ×3, vision-capture.md ×3,
  read-file-service.md ×2, llm-normalization.md ×9, lifecycle.md alias), and the
  self-report belt undocumented (new engine-facts row + observer.md §seatbelt paragraph +
  lab intake.md cross-link). look-back: the Execute sweep grepped `MODEL_SONNET`; the
  prose «Sonnet 5» spelling escaped it — that's why the re-verify gate exists.
- [x] Step 3 (dry gate): DONE — `tooling/dry/check.sh` GREEN exit 0 (×2); delta read:
  0 new symbols, 0 card candidates; jscpd 59 pairs 0 new; hatches 0 (+0) — no owner
  proposal needed; probe cross-check recorded HIT (`kpi record hit`, runs 52 · hits 14);
  do-or-drop: one `### dry` row aged 4 days — stays. look-back: first run's tail cut the
  delta lines — re-captured the FULL output to scratchpad before claiming the numbers.
- [x] Step 4 (/test-quality): DONE — property tests: observer unknown-kind + action_payload
  already covered; ADDED the fix-6 marker-family property (SELF+REPLY any-order,
  idempotent re-parse, machine-line never in body) + [[SELF: fragment in the scrubber
  samples (7/7). Manual mutation battery on claim_guard: first run ALL 5 MUTANTS SURVIVED
  593 tests — root-caused to the venv's editable .pth: worktree pytest imported the MAIN
  checkout's production code (syntax-broken file ran green). Fixed on the spot:
  `tests/conftest.py` prepends its own tree root + guard
  `tests/test_import_tree_integrity.py`; re-run: 5/5 mutants killed (3–4 fails each).
  The true-import rerun unmasked 2 REAL reds (provider equality pins without
  self-report.md) — fixed. Journaled selfheal repair 194. look-back: the surviving mutants
  were treated as «prove the tests wrong» not «tests are weak» — the systematic-debugging
  probe (break the file, run) found the import lie in one step.
- [x] Step 5 (/audit): DONE — radon/lizard: C/D ranks all pre-existing MCP tool-ladder
  bodies (recorded, not refactored at Post-work); vulture: Protocol-parameter false
  positives + side-effect imports (ruff-green); bandit 7×B608 = the house
  constant-fragment + `$N`-params pattern (false positives, database.md); pip-audit:
  0 known CVEs; gitleaks over the 23 phase commits: 0 leaks, exit 0. No high-confidence
  reachable issue → nothing blocked. look-back: I verified the B608 sites read `$1/$2`
  params rather than trusting the pattern name.
- [x] Step 6 (reviewer fan-out + receiving-code-review): DONE — 6 Sonnet reviewers on the
  explicit phase sha list (ф5а docs + owner hook flip excluded); mutators isolated in
  worktrees with PG_TEST_NS; both agent worktrees removed after harvest (zero `agent-*`
  left). Yield: code-reviewer 1 major + 1 minor + 2 pre-existing (journaled 196: lab
  provider return-not-yield vs DI §4; logging.md DEBUG-level lie journaled 195);
  silent-failure-hunter 3 CRITICAL + 1 HIGH + 1 MEDIUM; type-design 6 rated types with a
  ranked list; comment-analyzer 4 wrong-now + 3 will-rot (incl. the web-verified
  `stop_hook_active` agency error); simplifier 3 behaviour-preserving simplifications
  (patch harvested + applied); pr-test-analyzer 7 evidence-backed gaps (two critical:
  production self_check wiring deletable with 1089 greens; the `reason_important` FSM
  relay droppable with 3426 greens). ALL implemented or dispositioned: fixes in
  `105ca997a` (30 files, incl. kill-switch ERROR, parsed+matched anchor with the zero
  case, non-list/non-dict [[SELF: bounce, `_Violation` dataclass, `__post_init__`
  exclusivity, dropped bare-except in producer_state, `DoctorLinkDuty`-typed
  doctor_names, 11 new tests); ManagerReason rollout deferred as a `### dry` row WITH
  the simplifier's counter-fact (3 sites at 7 params — drift-prevention, not a cap fix);
  SFH's max_turns-vs-Stop-hook SDK question goes to the owner report (unverifiable
  here). look-back: the simplifier and type-designer DISAGREED on ManagerReason — I kept
  both halves honest in the dry row instead of averaging them.
- [x] Step 7 (final verify): DONE — full suite after all fixes: one shard-drift red
  (regenerated via the gate), one e2e flake (`test_producer_happy_path_sends_to_lab` —
  failed once under xdist, passed in isolation 4/4 AND in both subsequent full runs);
  final state: **8168 passed / 2 skipped / 1 xfailed, exit 0, TWICE consecutively**;
  ruff clean (1 format fix re-verified 17/17), mypy clean on the 17 changed files; dry
  gate GREEN exit 0. look-back: the flake got three re-runs before being called a flake,
  and it is named here rather than silently absorbed.
- [x] Step 8 (/commit): DONE — two commits: `353405f37` (gates 0-5 fixes: import-tree
  truth guard, unmasked pins, doc re-sync, property+mutation coverage) + `105ca997a`
  (step-6 reviewer findings, 30 files). Owner's `scripts/claude-account/README.md` never
  staged (lives in the main checkout). look-back: the gates-0-5 commit went in BEFORE
  dispatch so reviewers saw fixed code — per the retro-P13 dispatch rule.
- [x] Step 9 (close phase): DONE — citation-sweep: 2026-07-24-conveyor-2-fix-6-plan.md ·
  2026-07-24-conveyor-2-fix-design.md · handoff/conveyor-2-fix-6.md → 0 external hits
  (the three cite only each other + the backlog row, all deleted in this commit); plan +
  hand-off + backlog row DELETED; the DESIGN deleted too — fix-6 is its LAST phase (6 of
  6; fix-1..5 closed earlier, no other backlog reference). Orphan sweep: every remaining
  plans/ + handoff/ file has a backlog row (checked by name, 27 OK / 7 OK). Worktree
  sweep: both `agent-*` copies+branches removed at step 6; `worktree-f5a-design` belongs
  to the live parallel session (untouched). Next phase: NONE seeded — Конвейер-5 runs
  with no Design→Plan cycle by owner order (its backlog row is the queue). This ledger
  written and staged. look-back: I re-checked the design was not multi-phase-referenced
  before deleting it — the backlog carries no other row naming it, and fix-1..5 rows are
  long gone.
