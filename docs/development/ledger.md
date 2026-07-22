# Ledger — selfheal ф3 Post-work session (2026-07-22)

Quality gate over the ф3 Engine diff (`da7ed7ba..e218dee3` at entry; fixes landed as
`7dd751da` + `31aff298`). Phase closed, ф4 seeded.

## Step ledger
- [x] Step 0: DONE — full `pytest tests/` → **7503 passed, 1 xfailed, 29.4s**; anti-reward-hacking
  test-diff read: `git diff da7ed7ba..HEAD --stat -- tests/` = 12 files, **1179 insertions, 0
  deletions**, zero removed `assert` lines (grep `^-.*assert` empty).
  look-back: re-checked the range for interleaved foreign commits (`git log da7ed7ba..HEAD`
  grep -v "selfheal f3" → empty, 27 commits all ours) — the T7 foreign-file sweep incident
  made this the first thing to verify, and it was clean.
- [x] Step 1: DONE — ruff clean, format clean, `mypy` (strict per pyproject) on the 23 changed
  files: 1 real error (`test_repair_queue.py:110` `int | None` into `list.index`) → fixed with
  a narrowing assert (strengthens the test), re-run → **no issues in 23 source files**.
  look-back: the Execute hand-off claimed "mypy strict clean" — the miss survived because that
  session scoped mypy differently; I re-ran on the exact changed-file list, which is what
  /lint specifies, and fixed what it surfaced.
- [x] Step 2: DONE — triggers stated: **db-audit TRIGGERED** (store/repair_queue SQL) → all `$1`
  parameterized, zero f-string SQL (grep hit 0), `repairs.status` + FK columns indexed in
  001_init.sql, no schema change this phase, batch tool not a hot path → PASS. mock-sync (no
  `bot.*`/aiogram in diff), e2e (no bot feature flow), perf (Saturday batch, no hot path),
  doc-artifact gate (only a one-line citation repoint in `.claude/commands/process-retro.md`,
  no spec/user/brain artifact) → NOT triggered, stated not skipped.
  look-back: re-checked whether tooling SQL counts as the trigger's "SQL touched" — yes by the
  letter; ran the audit against the selfheal DB's own schema rather than skipping because the
  command's scan list is bot-centric.
- [x] Step 3: DONE — `tooling/dry/check.sh` → **GREEN**: jscpd 85 pairs / 0 new, registry OK,
  size+symbols ratchets OK, hatches 0 (+0). delta read: 0 new symbols, 0 card candidates.
  Probe cross-check recorded: `kpi record hit` (runs 41 · hits 6 · misses 1). Backlog `### dry`
  do-or-drop sweep: zero rows exist → no-op.
  look-back: the KPI tool prints its "append the observations row" reminder unconditionally —
  the rule owes a row only on a miss; recorded a hit, no row owed.
- [x] Step 4: DONE — hypothesis: 7 property tests written (`test_properties.py` — overlaps
  symmetry, split_ready exact partition, batching completeness/no-overlap/cap, parse totality
  ×3, retro-accounting fail-closed) → **2 real bugs found and fixed in PRODUCTION**
  (`coerce_float`/`coerce_int` in claude_proc.py; wrong-typed JSON fields crashed the
  "fail-closed" parses — `TypeError: float() ... not 'list'` falsifying examples). Mutation
  analysis: ~10 decision points; 2 surviving mutants killed with new tests (priority_rank
  default → plain-row assert; `is_error` missing-key default → direct `_parse_outcome` test);
  `_budget_exhausted` `>=`→`>` boundary recorded as justified skip (float equality,
  measure-zero, heavyweight harness). Subsuite 115 passed post-fix.
  look-back: verified the coercion fix keeps legit numeric strings ("4.68") parsing; later
  hardened non-finite + negative at step 6 on the type-design finding.
- [x] Step 5: DONE — radon/lizard: 1 C-rank (`enumerate_estate` CCN 13) — PRE-EXISTING, this
  phase only added the `close_doors` flag → recorded, not refactored (scope). vulture: 0.
  bandit: 1 Medium (`/tmp/selfheal-conductor.lock` B108) — deliberate overridable
  single-instance lock on a single-user box → recorded. Fixed from the AI passes: hung-retro
  `subprocess.TimeoutExpired` failed the WHOLE run (test written red first →
  `retro_workload_timeout` degradation) + leaked verifier `mkdtemp` sandbox (rmtree in
  finally). pip-audit: pyasn1 CVE-2026-59885/59886 → bumped 0.6.3→0.6.4, re-run clean.
  gitleaks on `da7ed7ba^..HEAD` → **no leaks found** (28 commits). Fixes committed pre-dispatch
  as `7dd751da`; full suite 7512 passed before the commit.
  look-back: re-checked that the retro-timeout fix matches the module's own contract line ("a
  bad exit never kills the run") rather than my preference — the docstring said it first.
- [x] Step 6: DONE — 6 reviewers dispatched on the explicit sha list (`041728a1`…`7dd751da`),
  all `model: sonnet`; mutators (code-simplifier, pr-test-analyzer) in `isolation: worktree`
  with `PG_TEST_NS=<agent>`; read-only four in the shared tree, tree untouched until all four
  returned. Yield: simplifier 2 refactors (applied from saved patch); silent-failure 1 CRITICAL
  (decoy evaluation skipped on timeout/crash — moved to `_run_with_pool`'s finally + regression
  test) + 4 smaller (id-file alarm + corrupt-guard, logged rmtree, TimeoutError comment, decoy
  inflating `done`); type-design 8 accepted (demoted counter, decoy probe validation, store
  Literals, AttemptResult/EngineLimits `__post_init__`, negative-coercion clamp, tolerant
  `hard` read) + 2 push-backs with reasoning (ClaudeOutcome `__post_init__` conflicts with the
  `_FAILED` sentinel; bidirectional AttemptResult rule is wrong for green decoys);
  comment-analyzer 1 CRITICAL (fixer prompt carried `REPAIR CLASS: decoy` — planted rows now
  neutral class+seed_key, identity only in the holdback id file) + stale `_sum_tokens` ref +
  limits docstring; pr-test-analyzer 3 critical coverage gaps (foreign-live interlock, D21
  demotion, fixer-fail/no-commit short-circuits — each proven by a SURVIVING mutation probe) +
  5 more → 12 new tests added, all probes now killed. BONUS production find via the new
  timeout test: `run_claude` leaked the whole fixer process tree on outer cancellation →
  `CancelledError` now kills the process group (orphan-pgrep asserted in-test). Worktrees
  removed the moment findings were harvested; `git worktree list` = main checkout only.
  Fixes committed as `31aff298` (14 files, 464 insertions).
  look-back: both mutator worktrees were created at month-old `main` despite the baseRef pin
  (agents self-corrected; process-observations row appended); reviewer yield ~20 accepted
  findings from 6 agents ≈ the dry-3-fix scoreboard baseline, so no model-tier revert owed.
- [x] Step 7: DONE — fresh full `pytest tests/` → **7524 passed, 1 xfailed, 29.3s**; ruff +
  format + mypy on the 14 review-round files → clean ×3.
  look-back: confirmed zero agent worktree copies on disk BEFORE the final suite so no
  repo-walking grep could read a stale copy.
- [x] Step 8: DONE — post-work fixes committed by name: `7dd751da` (steps 1–5: coercion,
  retro-timeout, sandbox cleanup, property tests, pyasn1) + `31aff298` (step 6: decoy stealth,
  close-out breaker eval, cancelled-session kill, demoted counter, Literals, 12 tests).
  `.env`/secrets untouched; the two foreign dirty files (`conveyor-5-brain-case-bank.md`,
  `2026-07-10-dry-4-research-brief.md`) never staged (verified in both commits' `--stat`).
  look-back: re-checked `git show --stat` on both commits for a foreign-file sweep — the T7
  incident's lesson; both clean.
- [x] Step 9: DONE — citation-sweep: `2026-07-22-selfheal-f3-plan.md` → 0 external hits;
  `handoff/selfheal.md` → 1 hit in the SURVIVING design (`...bootstrap-design.md:412`) which
  stays valid because the path is recreated in-place as the ф4 seed (dev-hand-off stem rule),
  1 hit inside a `docs/compact-snapshots/` session transcript (machine archive, never
  repointed). Plan DELETED (`git rm`); hand-off REWRITTEN as the ф4 seed (NEXT: Plan, no stage
  ticked, grounded in design §H/§I/§J/§K + backlog row); backlog ф3 row deleted, ф4 row →
  **NEXT: Plan**. Design survives (lives until ф9, D30). Orphan sweep: every plans/+handoff/
  file has a backlog row (basename loop → zero NO-ROW hits). Worktree-branch sweep: zero
  `worktree-agent-*`/`selfheal/fix-*` branches (`git branch -a` grep empty). No feature
  retired this phase. process-observations: **1 row appended** (Agent-tool worktrees ignore
  the `worktree.baseRef` pin). No deploy — owner-authorised step, untouched.
  look-back: checked whether the design is at its LAST phase (no — ф4…ф9 remain, design
  stays); checked the old `2026-06-26-selfopt-design.md` for orphanhood — still referenced
  from the backlog, kept.
