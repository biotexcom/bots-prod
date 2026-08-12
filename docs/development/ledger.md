# Ledger — selfheal-hook-shadow POST-WORK (2026-08-12)

Phase diff: `f4c27dafd..8f7f91c19` (Execute) + Post-work fixes `f8bac4545` ·
`072d62352` · `1f362199c`. Baseline respected throughout (plan §8): the suite is 1-failed
on a clean tree (`test_skill_size_drift`, repair 815) and `battery-b` scenario 4 is RED
(repair 817) — neither is this phase's.

## Step ledger

- [x] Step 0: DONE — two consecutive full runs: `1 failed, 9935 passed` EACH, the one
  failure being the documented pre-existing `test_skill_size_drift`; the phase's test diff
  has zero deleted test files and its 4 removed lines are an import reshuffle, a kwarg
  dropped by the twin extraction, a comment, and `_MIGRATION_FILES = 7 -> 8` — no weakened
  assertion. look-back: I re-checked the removed lines by grepping the raw diff for `^-`
  rather than trusting the stat; the flake rule (0b) fired later — the simplifier reported
  one xdist DB flake in ITS worktree — and was honored at step 7 (module ×3 green).
- [x] Step 1: DONE — ruff check clean over the phase's 27 changed .py files; ONE format
  drift fixed (a stray blank line before this phase's own guard test); `uv run mypy apps
  libs main.py` → Success, 683 files. look-back: I also ran `ruff format --check`, which
  the Execute claim "ruff clean" had not covered — that is where the one finding hid.
- [x] Step 2: DONE — `/db-audit` TRIGGERED (migration 008 + store SQL): no findings
  (CHECK-widening is a superset, all queries `$1`-parameterized, `battery-c.sh`'s psql
  interpolations are script-constant fixture cleanup). Spec-gate TRIGGERED for
  `docs/system/tooling/selfheal.md`: all 19 cited symbols re-grepped present, all 6 limit
  values match, 12-hook and 16-scenario counts verified. `/mock-sync` `/e2e` `/perf` NOT
  triggered (no bot code, no feature flow, no Python hot path in the diff) — stated, not
  skipped silently. look-back: the 13th grep hit for the stanza marker was the lib's own
  header comment, chased down rather than counted as a mismatch.
- [x] Step 3: DONE — dry gate GREEN: jscpd 40 pairs 0 new · size ratchets OK (C901 33/33)
  · delta read: 0 new symbols, 0 card candidates · no new radar pairs (KPI: neither hit
  nor miss recorded — no sample) · hatches: 0 (was 0, +0) — no owner line owed · both
  `### dry` backlog rows are 9 and 15 days old, under the do-or-drop month. Header-only
  shard/FEATURES regens discarded per the step-7 rule. look-back: I checked each staged
  regen's diff before discarding — all were the volatile `generated:` line only.
- [x] Step 4: DONE — property tests added (`test_properties.py`): manifest write/read
  roundtrip, parser never-raises on arbitrary lines, tally exact-partition; the
  `ts == since` window boundary pinned deterministically and PROVEN by a live mutant
  (`<`→`<=` applied → 2 failed → reverted). `evaluate_rung` was already two-sided on all
  five gates. look-back: the partition property also covers the boundary, but the
  deterministic pin was kept so a per-file run still kills the mutant.
- [x] Step 5: DONE — audit CLIs: vulture 0 · bandit 1 Medium (pre-existing, int-typed
  probe string — no action) · pip-audit 0 CVEs · gitleaks 21 commits 0 leaks. Pre-mortem
  found TWO real bugs, both fixed RED-first in `f8bac4545`: rotation starved settle (the
  same-run ingest rotated the window's evidence away before the rung was judged — under
  real traffic nothing could ever promote) and the battery-red enforce revert left the
  approved-config sha stale. Residual zombie-bundle edge journaled (repair 836).
  look-back: before fixing rotation I verified the run ORDER in the conductor (3c before
  8a) and that no test covered the interaction — the fix direction (never rotate under a
  live ladder) preserves every window with growth bounded by the bundles' own lifecycle.
- [x] Step 6: DONE — six reviewers dispatched on the sha range (sonnet; mutators in
  worktrees with PG_TEST_NS). Yield: code-reviewer CRITICAL (the sourced-lib regex could
  not cross `$(dirname "$0")`'s embedded quotes — I8 blind for 6 of 12 hooks) FIXED;
  comment-analyzer CRITICAL (archive.py's C15 widening dropped; its comment claimed it)
  FIXED + hook-comment fixes shipped through the door (`072d62352`, marker + battery
  18/18 + sha re-stamp + journal 839); silent-failure CRITICAL (stamp bool discarded →
  park `stamp_failed`) and HIGH (`fixed` without its commit → undo swap, restore bundle,
  retry) FIXED; type-design HIGH (shadow_lane four disk reads vs "one reader" — now reads
  `context.shadow_manifest`) FIXED, second HIGH (InstallStamp fold) journaled 840;
  consistency guards added (RungTally/RungVerdict/AdmitResult); pr-test-analyzer's 7 gaps
  closed with tests, 6 proven non-vacuous by applied-then-reverted mutations, warn-stage
  battery scenarios 15a/15b added (16→18, mutation-proven); code-simplifier: empty diff
  ("already tight"); quarantine same-second collision journaled 841. Both reviewer
  worktrees auto-cleaned; zero `agent-*` copies at step 7. look-back: my mutation-probe
  restore (`git checkout --`) clobbered my own uncommitted fixes once — re-applied from
  context and re-run green; the lesson (commit before probing) is in the self-review.
- [x] Step 7: DONE — fresh evidence after ALL fixes: `uv run pytest tests/` → 1 failed
  (the documented pre-existing) / 9959 passed; `test_conductor.py` ×3 → 73 passed each
  (the flaked module clean in the main checkout); all 8 batteries → only battery-b
  scenario 4 red (baseline); mypy canonical Success 683 files; `mypy tests/` 26/26
  ceiling; ruff check + format clean on every changed .py; shard regen run LAST,
  header-only diffs discarded. look-back: the earlier ruff run "824 errors" was my own
  xargs feeding .md/.json into ruff — re-run scoped to .py before believing it.
- [x] Step 8: DONE — Post-work fixes committed: `f8bac4545` (steps 1-5), `072d62352`
  (the hook-door comment fix, its OWN commit), `1f362199c` (step-6 fixes, 14 files
  +631/-44). look-back: files added by name in every commit, no `git add -u`.
- [x] Step 9: DONE — citation-sweep: 3 files (design + plan + hand-off) → 0 hits
  repointed (the only citations were `ledger.md`, rewritten here, and the backlog row,
  deleted here); the three files `git rm`'d; backlog row deleted and ф7's precondition
  updated to "both pre-phases CLOSED"; orphan sweep: 0 unreferenced files in `plans/` +
  `handoff/`; branch sweep: only `main` + `master` exist — nothing to delete or propose;
  NEXT phase: selfheal-ф7 is AUTONOMOUS machine work — no hand-off seeded by design.
  look-back: the ф7 row's "the two pre-phases above" would have dangled after the row
  deletion — caught by re-reading the section, not by any grep.
