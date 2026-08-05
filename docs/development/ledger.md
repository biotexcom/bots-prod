# Ledger — selfheal-f6-passport-leg · POST-WORK (2026-08-05)

Session model: the environment reports Opus 5 (1M context); `agent-models.md` puts Post-work on
Fable + ultracode. The mismatch was flagged to the owner in the FIRST line of the session before
any work (the owner had just run `/model` → Fable; the harness kept the session on Opus) — the
owner did not order a restart, so the session proceeded as flagged. Ran in worktree
`.claude/worktrees/selfheal-f6-plan` (branch `worktree-selfheal-f6-plan`) because the main
checkout is claimed by live session `18d6ce63` (PID 1736863, alive at every check, last at
step 9).

## Step ledger

- [x] Step 0: DONE — verify-gate: two consecutive full runs `uv run pytest tests/` → `9128
  passed, 7 skipped, 1 xfailed` EACH, 0 failures; the one module that flaked during Execute
  (`tests/apps/lab/services/test_board_service.py`, repair 539) re-run alone ×3 → `14 passed`
  every time. Anti-reward-hacking: the phase's test diff (`git diff 9f083dabf~1..HEAD --
  tests/`) is +1904/−2; both deletions are docstring rewording in the shim conftest; the only
  edits to existing tests ADD (a retry-registry row, shim branches) — no weakened or deleted
  assertion. look-back: I re-checked the commit count claim (hand-off said 16, inclusive count
  is 17 + the fa86eceb2 docs commit) and pinned the range explicitly before anything else used it.
- [x] Step 1: DONE — `/lint`: `uv run ruff check` + `ruff format --check` on all 23 phase files
  → `All checks passed!` / `72 files already formatted`; `uv run mypy apps libs main.py` →
  `Success: no issues found in 661 source files`. Zero fixes needed. look-back: I confirmed the
  phase's own surface (`tooling/`, `tests/`) is outside the canonical mypy scope and did not
  re-judge it here — the tests-tree ratchet catches it at step 7 (it did).
- [x] Step 2: DONE — conditional gates: `/db-audit` TRIGGERED (two SELECTs changed in
  `repair_queue.py`/`checker.py`) → no findings: no migration in the diff, the `{predicate}`
  splice is a module constant (sanctioned non-user interpolation), `idx_repairs_status` +
  `idx_artifacts_kind` cover the reads, single-consumer queue unchanged. Doc-artifact gate
  TRIGGERED (`docs/system/tooling/selfheal.md` edited) → spec-template self-review gate run:
  every cited symbol re-grepped live (run_home_skill_repairs · _main · PASSPORT_CLASSES ·
  build_fact_sheet · 42 SUBJECTS · backup/restore/digest/changes_outside ·
  cluster_parked_findings · caps 4/$8/$70 · _Tally.home_cost_usd · migrations 005+006 ·
  gitignored backups · AttemptResult.__post_init__) — zero stale citations. `/mock-sync` NOT
  triggered (no bot.* / aiogram surface in the diff) · `/e2e` NOT triggered (no feature flow) ·
  `/perf` NOT triggered (weekly tooling, no hot path). look-back: I initially assumed db-audit
  was app-DB-only and re-read the trigger — "SQL touched" matched, so it ran; stating the three
  non-triggers explicitly instead of skipping silently.
- [x] Step 3: DONE — dry gate `tooling/dry/check.sh` → `== dry gate: GREEN ==`: canary hit ·
  jscpd 40 pairs, 0 new, 0 healed · size ratchets C901 34/34, PLR0912 8/8, PLR0913 55/55,
  PLR0915 22/22 all OK · symbols ratchet 0 new undocumented. delta read: 0 new symbols, 0 card
  candidates. Probe cross-check: no new radar pairs — recorded NEITHER hit nor miss per the
  skill. hatches: 0 (was 0, +0) — no owner-proposal line owed. Do-or-drop: all three `### dry`
  rows dated 2026-07-27..2026-08-03, none older than a month — nothing to drop. Regen staged
  only `generated:` sha stamps (8 files × 1 line), rode the step-6 commit. look-back: I re-ran
  the gate a second time to capture the full log for these numbers rather than quoting from the
  tail of the first run.
- [x] Step 4: DONE — `/test-quality`: manual mutation analysis over the changed modules found 2
  surviving mutants, both closed and KILL-PROVEN (mutant applied → RED, reverted → GREEN,
  production code byte-identical after): (1) `changes_outside` fence trailing-slash drop →
  hypothesis property test against an independent `Path.is_relative_to` oracle + a
  sibling-name-prefix example (`test_home_files.py`); (2) `backup_skill` prune-order mutant
  `[keep:]` (deletes the attempt's own rollback root, count unchanged) → the prune test now
  pins the newest snapshot survives. Evidence: mutant runs `2 failed` / `1 failed`, final
  `15 passed`. Committed as `5ac0852b4`. look-back: I checked the other high-logic predicates
  (versions degrade paths, the stamp gate, PASSPORT_CLASSES branch, SQL/Python lane parity)
  against existing tests before deciding only two mutants survived.
- [x] Step 5: DONE — `/audit`: radon avg A(3.38), no D/E, five C-ranks all inside the green
  size-ratchet caps → no action; vulture 0; bandit 0 High, 1 Medium (B608 `checker.py:348`) —
  pre-existing (f5a commit `55e0b82bc`, outside the phase range) and interpolates a typed int →
  recorded, no fix; 8 Low = by-design subprocess use. Types/try-except/pre-mortem passes on the
  new modules: narrow reasoned catches, frozen slotted dataclasses, no findings. `uv run
  pip-audit` (advisory): 4 pre-existing tree CVEs — aiohttp 3.14.1→3.14.2 (PYSEC-2026-3547),
  cryptography 48.0.1→49/50 (3 PYSECs) — none introduced by the phase (no dependency changes in
  the diff); routed to the owner findings table, a dep bump is its own change. gitleaks
  (BLOCKING) on `9f083dabf^..HEAD` → `18 commits scanned … no leaks found`. look-back: I
  git-log-verified the B608 site predates the phase instead of trusting the range assumption.
- [x] Step 6: DONE — `/pr-review-toolkit:review-pr`: all 6 reviewers dispatched on the explicit
  sha list, `model: sonnet`, mutators (code-simplifier, pr-test-analyzer) in isolated
  worktrees; pr-test-analyzer died on an upstream API error mid-response and was re-dispatched
  ONCE (an upstream 500 = the review had not happened). Findings processed via
  `superpowers:receiving-code-review`: APPLIED — simplifier's 3 extractions (ported by hand
  from its uncommitted worktree, one false "beside" comment corrected in transit), 3
  comment-analyzer wrong-facts/citations, 8 type-design fixes, 7 silent-failure fixes, 11 new
  tests (incl. both severity-8 coverage gaps: caps bind behaviorally; a dying fixer session
  restores its partial edit). PUSHED BACK (2): AuditFinding.__post_init__ (would duplicate the
  single-producer smart constructor and reshuffle drop-vs-reject semantics), SkillBackup
  NewTypes (one kwargs-only producer). JOURNALED (2): _Tally home-slice restructure → repair
  543; all-42-unknown fact-sheet floor → repair 544. NON-ACTIONABLE (1): plan-§ cites inside
  docs that die at this close. ACCEPTED-AS-NOTED (1): untested thin CLI wrappers (sev 3).
  Worktrees: both agent copies removed, `git worktree list` shows zero `agent-*`; branch
  `worktree-agent-ae0b0b7557b79b2c4` (no unique commits) deleted. Spec re-synced to the changed
  behaviour in the same pass (witness globs incl. hooks, `home_restore_failed`, `unrestored`,
  `rot_symbol_drift`). Commit `1fed0ceef`. look-back: what I almost missed — the simplifier's
  new conductor comment repeated the exact spatial claim the comment-analyzer had just refuted;
  caught because I re-read its diff against the comment findings before porting.
- [x] Step 7: DONE — final verify: first full run caught the tests-tree mypy ratchet at 28 > 27
  (ONE error, mine — `test_versions.py` var-annotated) → fixed, then TWO consecutive full runs
  `uv run pytest tests/` → `9139 passed, 7 skipped, 1 xfailed`, 0 failures EACH; `uv run ruff
  check tooling/selfheal tests/tooling/selfheal` → `All checks passed!`; `uv run mypy apps libs
  main.py` → `Success: no issues found in 661 source files`; `mypy tests/` error count = 27 =
  ceiling. look-back: the ratchet firing was the full-suite discipline paying off — the tooling
  subset had been green all along; I did not re-baseline the ceiling down since 27 is exact.
- [x] Step 8: DONE — post-work fixes committed: `5ac0852b4` (steps 1-5: witness property test +
  prune-order pin + dry regen stamps) and `1fed0ceef` (step 6: six-reviewer findings, 13 files,
  +539/−95). Nothing left uncommitted (`git status` clean before step 9). look-back: split into
  two commits at the natural boundary (pre-dispatch checkpoint vs review harvest) so reviewers
  branched from committed state — the step-6 dispatch rule, not an afterthought.
- [x] Step 9: DONE — close: citation-sweep: `selfheal-f6-passport-leg` +
  `2026-08-05-selfheal-f6-passport-leg-plan.md` → 4 hits — backlog row (rewritten this commit),
  ledger (replaced by this file), `limits.py:30` + `test_limits.py:24` (durable phase-name
  comments with owner dates, not file references — no repoint needed); test_versions.py already
  re-cited to the plan's commit sha `2ccad1830` at step 6. DELETED: the plan + the hand-off;
  backlog rows ф6 + f6-leg replaced by ONE pending row `selfheal-ф6-merge` (the ff-merge into
  master — blocked by the live foreign claim `18d6ce63`, exact commands in the row). The design
  SURVIVES (serves ф7-ф9; deleted at ф9's Post-work). Orphan sweep: every file in plans/ +
  handoff/ is named in a backlog row — zero orphans. Branch sweep: zero `worktree-agent-*`
  branches; `worktree-selfheal-f6-plan` is UNMERGED by design (the pending row names it);
  other worktrees belong to locked/live parallel sessions — untouched. NO next-phase hand-off
  seeded: ф7-ф9 are AUTONOMOUS machine phases (backlog line 97) — no human-cycle session will
  read one. Knowledge-sync gate: the spec was synced at steps 2+6 (this session changed
  behaviour only via the step-6 fixes, and those spec deltas shipped in `1fed0ceef`).
  journaled-observations this session: **2** (repairs 543, 544 — both step-6 deferrals; the
  step-4/5 findings were all fixed in-session, nothing else tripped). look-back: I checked
  whether ф7 needed a seeded hand-off before NOT creating one — the backlog's "AUTONOMOUS (no
  human cycle)" line is the evidence, not an assumption; and the pending merge got a NAMED home
  (backlog row + the owner report) before the hand-off carrying it was deleted.

## Merge chain — NOT DONE here, by mechanism
The Execute commits + both post-work commits live on `worktree-selfheal-f6-plan`, not `master`.
The ff-merge needs the MAIN checkout; that checkout is claimed by live session `18d6ce63` (PID
1736863, `ps`-verified alive 2d6h at step 9) and this session is worktree-isolated (its own hook
refuses git ops aimed there; `ExitWorktree` is a no-op for a `--worktree`-launched session).
The landing is the `selfheal-ф6-merge` backlog row: two commands + a worktree removal, runnable
by ANY session in the main checkout once the claim frees.
