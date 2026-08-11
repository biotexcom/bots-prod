# Ledger — selfheal-engine-hardening POST-WORK (2026-08-11)

Phase commits audited: `8f5ebd21f`…`eb4897d54` (17, base `a29a8a99e`).
Post-work commits: `126096c1e` (cards debt) · `28777c2eb` (mutation-gap test) · `0d11c8595`
(review fixes) · `5f1c1d4d9` (rule accuracy) · `f708f5eed` (cards language) · this docs commit.
Session: main context; subagents ONLY at step 6 (six reviewers, Sonnet 5, mutators in
worktrees) + the step-2-of-door-contract zero-context wording reader at the rule edits.

## Step ledger

- [x] Step 0 (verify-gate): DONE — two consecutive full runs `uv run pytest tests/` →
  `9841 passed, 1 failed` IDENTICAL both times; the one red is
  `test_skill_size_drift.py::test_skill_and_command_files_within_house_cap`
  (`dev-plan/SKILL.md` 284/250), proven pre-existing at the base commit
  (`git show a29a8a99e:.claude/skills/dev-plan/SKILL.md | wc -l` → 284; repair 809).
  Anti-reward-hacking test-diff scan: every removed assertion replaced STRONGER (`exit 3` →
  `startswith` + a new output-carrying test; `stamped == 2` → `== 4` with `runs_covered`;
  wave tests → the 138-line scheduler suite). look-back: I checked the deletions cluster by
  cluster against their replacements, not just the grep counts; the migration-count change
  (`applied == 6` → `_MIGRATION_FILES`) is the one I judged borderline — the real assertions
  there are the `_TABLES` existence checks, which stayed.
- [x] Step 1 (/lint): DONE — ruff over the phase's 32 changed .py files → `All checks passed!`,
  all formatted; `uv run mypy apps libs main.py` → `Success: no issues found in 683 source
  files`. look-back: nothing missed — tooling/ is outside the canonical mypy surface by
  testing.md's scope line, so no tooling claim is made here.
- [x] Step 2 (conditional gates): DONE — TRIGGERED: `/db-audit` (migration 007 + store SQL →
  no issues; 007 proven applied live — `heartbeat_at`/`pid` exist; 0 malformed metas; the
  stamp's status set matches the live constraint exactly) and the spec self-review gate
  (`docs/system/tooling/selfheal.md`: 13/13 cited symbols re-grepped, Files footer carries the
  4 new modules + 007). NOT triggered: `/mock-sync` (no `bot.*`/aiogram change), `/e2e` (no
  feature flow — tooling only), `/perf` (no hot path — Saturday batch), user/brain templates
  (no manager surface, no brain). look-back: I scoped db-audit to the selfheal DB, which is
  what the diff touched — the skill's default bot-DB scope had zero changed files.
- [x] Step 3 (dry gate): DONE — first run RED on 26 stale + 1 unstamped CARDS, all
  pre-existing (0 apps/libs files in the phase diff; repair 19 armed the freshness tooth
  the same morning, commit `77dc1e17d`). Paid in `126096c1e`: 27 cards re-read against
  `git diff <stamp-sha>..HEAD -- <scope paths>`, 10 content-fixed, 17 restamped after
  verification, `card_dates` got a real sha for its "fix-3 T11" stamp, `cards-libs-flows.md`
  split at the 250 cap into `cards-libs-flows-brain.md` (the flows-confirm precedent).
  Re-run: `dry gate: GREEN`, `cards freshness: 0 stale · 63 fresh · 0 unstamped`.
  delta read: 0 new symbols, 0 card candidates. No new radar pairs → KPI records neither hit
  nor miss («no new radar pairs»). hatches 0 (was 0, +0). do-or-drop: no `### dry` row older
  than 1 month (oldest 2026-07-27). Journal row 810 records the debt-payoff observation.
  look-back: the full suite later caught 3 RU quotes my card prose introduced
  (`test_language_policy` — check.sh does NOT run it), fixed in `f708f5eed`; the gap
  «gate green ≠ language-policy green» is the step's own miss, named here.
- [x] Step 4 (/test-quality): DONE — the phase ships a hypothesis property test (scheduler
  conflict invariant); manual mutation sweep over the new branches found ONE surviving mutant
  (`pid_is_alive` PermissionError → False would pass the suite) — killed by
  `test_a_foreign_users_pid_counts_as_alive` (`28777c2eb`), production code untouched.
  Truth tables pin `is_env_death`'s 3 conjuncts, reap boundaries, `next_retry_at`
  (03:00/2h/KYIV), the zone-qualified systemd stamp, `mark_report_shown`'s full set.
  look-back: the PermissionError branch was untestable without patching `os.kill` (suite runs
  as root) — the test says so in its docstring, so nobody "simplifies" the patch away.
- [x] Step 5 (/audit): DONE — radon avg A(3.1), 3 C-ranks all inside the untouched C901
  ratchet (33/33 OK); vulture 0; bandit: B608 false positive (typed `int` into probe TEXT,
  `checker.py::_report_probe`), 2×B108 accepted /tmp designs (`SPILL_DIR` — janitor-swept —
  and the conductor lock; single-admin box, recorded not fixed); scheduler parked-waiter
  protocol traced deadlock-free (a parked worker implies non-empty in-flight → a release
  always arrives); `uv run pip-audit` → `No known vulnerabilities found`; gitleaks over
  `8f5ebd21f^..HEAD` (18 commits) → `no leaks found`. look-back: the two B108s are
  pre-existing design, so the reasoned-pass lines above are the record, not a silent skip.
- [x] Step 6 (review-pr fan-out): DONE — six reviewers dispatched on the phase range with
  explicit shas, `model: sonnet`, mutators (`code-simplifier`, `pr-test-analyzer`) in
  isolated worktrees with `PG_TEST_NS`; all worktrees removed after harvest (`git worktree
  list` → main only; commit gate satisfied). Yield: simplifier 0 edits (5
  considered-and-rejected, each matching a LOCKED decision) · guidelines 1 finding (31
  ephemeral §-citations) · silent-failures 4 (1 critical: crashed repair reads "completed") ·
  type-design 6 (1 real home-lane bug: missing fuse reset) · comments 6 (incl. the false
  "spent anything" claims + 2 stale rule fragments) · tests 8 gaps, 2 PROVEN by live probes
  (gate ordering; `retry_schedule_failed` meta). All verified against the code before fixing;
  fixes in `0d11c8595` + `5f1c1d4d9`. Rejected with reason: scheduler parallel-arrays merge
  (invariant now guarded by the release assert + the property test; the merge would rebuild
  the keys list per take for no behaviour gain) · heartbeat respawn (PID liveness, not the
  heartbeat, is what reaping stands on — noted in the code comment) · TG-7
  `_restore_after_env_death` (covered via the shared `_open_restore_failure` sibling test).
  look-back: the citation sweep skipped migration 007 ON PURPOSE (database.md §18 — applied
  migrations are immutable); its header §-citation stays dangling and is named here rather
  than silently "fixed".
- [x] Step 7 (final verify): DONE — after ALL fixes: two consecutive full runs →
  `9851 passed, 1 failed` both times (the same repair-809 red, nothing else); ruff over all
  changed files clean; mypy canonical `Success: no issues found in 683 source files`; dry
  symbol shards regenerated LAST, all 7 diffs header-only (`generated:` sha) → checked out,
  `symbols --check: OK (7 shards)`. look-back: the shard regen after the fix batch is exactly
  the repair-562 trap the skill names — running it last, then dropping header-only diffs,
  left the lock green.
- [x] Step 8 (/commit): DONE — fixes committed incrementally as they went green:
  `126096c1e` · `28777c2eb` · `0d11c8595` · `5f1c1d4d9` · `f708f5eed` (rule edits in their
  OWN commit per the door contract, with the wording-reader pass; reader findings fixed in
  place). look-back: nothing uncommitted remained before step 9 (`git status` clean at the
  step-7 check).
- [x] Step 9 (close): DONE — citation-sweep: design+plan+hand-off filenames → hits only in
  each other, the backlog row and this ledger, all deleted/rewritten in this same commit;
  code comments cite the design by COMMIT SHA (`design ee25a8030 §4.x`), which survives
  deletion via git history. Deleted: the two plan-docs + the hand-off + backlog row 96.
  Orphan sweep: 0 orphans (every plans/+handoff/ file referenced by a backlog row).
  Worktree-branch sweep: 0 `worktree-*` branches exist. Seeded the NEXT phase:
  `docs/development/handoff/selfheal-hook-shadow.md` (NEXT: Design), backlog row synced.
  look-back: the hook-shadow seed's pilot list is tagged «sync at apply time» — repair-row
  statuses move between sessions, and the seed must not be trusted verbatim at Design.

## Journal rows opened this session
- **810** — the stale-card debt payoff + the observation that arming a global tooth should
  carry or queue its own debt payment.
- **811** — the two stale rule fragments (timezone.md `now_kyiv()` overclaim; testing.md
  ceiling 27 vs the re-baselined 26) — a guard re-baseline must touch the rule text in the
  same commit.

## Numbers at close (re-derive, never copy)
- Zombie `running` rows: `psql -d selfheal -tAc "SELECT count(*) FROM runs WHERE
  status='running' AND finished_at IS NULL"` → 32 at close; expect 0 after the janitor's
  first REAL run.
- Catch-up set: the `mark_report_shown` WHERE, run live — 75 at Execute's count; the first
  attended session after the next run renders them IN FULL (owner ruling 2026-08-11).
- The pre-existing red: `uv run pytest tests/test_skill_size_drift.py` — goes green when
  repair 809 lands.
