# Ledger — selfheal-f7a — custody tooling (Post-work)

## Step ledger
- [x] Step 0: DONE — two consecutive full runs: `uv run pytest tests/` →
  `10038 passed, 7 skipped, 1 xfailed` twice (51.8 s, then 35.7 s). No module
  flaked at any point this phase (Execute's two reds were deterministic and
  root-caused), so the ×3 targeted re-run clause did not trigger.
  Anti-reward-hacking read of the phase's tests diff (1481 insertions / 26
  deletions): every deletion is a documented replacement — the link guard
  became anchor-aware, the cap test derives its row count, `_MIGRATION_FILES`
  8→9 — no weakened assertion.
  look-back: I read the minus-lines specifically, not the whole diff — the one
  place a weakening could hide; the cap-test rewrite is the plan-amended one
  (`1a955b5bc`), not a stealth edit.
- [x] Step 1: DONE — ruff `All checks passed!` + `25 files already formatted`
  over the phase's changed files; `uv run mypy apps libs main.py` →
  `Success: no issues found in 682 source files`.
  look-back: scoped ruff to the PHASE's file list (not git-diff-since-last-
  commit, which would have been empty after Execute's clean commits).
- [x] Step 2: DONE — TRIGGERED: `/db-audit` (migration `009_artifact_parts.sql`
  + selfheal SQL in store/repair_queue/checker/seed_estate/migrate_passports —
  No database issues found: FK indexed partially by design, bigint, additive
  nullable single-deploy, parameterized throughout, only-new-migration) and
  the `spec-template.md` self-review gate over `docs/system/tooling/selfheal.md`
  (13/13 added citations re-grepped live; ONE fix — the `_HOME_SKILL_SQL`
  quote said "reads:" but omitted the code's `COALESCE(..., FALSE)` wrapper,
  now verbatim). NOT triggered: `/mock-sync` (no `bot.*`/aiogram in diff),
  `/e2e` (no feature flow), `/perf` (no hot path — weekly batch tooling).
  look-back: the quote drift surfaced only on a character-level compare of the
  fenced block against the constant; a symbol-existence grep alone missed it.
- [x] Step 3: DONE — `tooling/dry/check.sh`: ast-grep canary hit · rule-tests
  5/5 · jscpd self-test OK · jscpd gate 40 pairs, 0 new, 0 healed · registry
  181 rows `--check` OK · size ratchets OK (C901 33/33 · PLR0912 8/8 ·
  PLR0913 51/51 · PLR0915 21/21) · symbols `--check` OK (7 shards) · hatches
  0 (was 0, +0 — no owner-proposal line needed) · symbols ratchet 0 new
  undocumented. Cards freshness RED — 63 stale — ALL INHERITED: the same
  `cards_freshness --check` at the PRE-phase commit `876952b52` (temp
  worktree) prints the identical `63 stale`; journaled as repair 1216
  (gate-friction: 810's blocking/reporting split was clustered away, the debt
  regrew 27→63). delta read: 0 new symbols, 0 card candidates. Probe
  cross-check: no new radar pairs — NEITHER hit nor miss recorded, per the
  zero-sample rule. Do-or-drop sweep: 3 `### dry` rows, added 2026-08-03 /
  07-28 / 07-27 — all younger than 1 month, kept. No unmigrated-site hits.
  look-back: I nearly began restamping cards before asking whose debt it was;
  the pre-phase A/B is what kept this stage inside its own scope.
- [x] Step 4: DONE — manual mutation analysis over the changed modules with
  named killers for each key mutant; TWO survivors found and killed: M1 (drop
  `Answer.correct`'s error guard — the only errored-answer test used
  `should_trigger=True` where the score is False either way) → killer test
  added; M10 (`_claims` resolved two dominant claims for one target by list
  order while `Move.dominant`'s docstring promised "exactly one source may
  claim a target" — a naked promise, ruler §3) → PRODUCTION fix
  `ConflictingClaim`, RED proven (`DID NOT RAISE` ×2) then green. Hypothesis
  properties added: `skills_opened` never raises on garbage and never
  repeats; `_already_asked` returns exactly the error-free queries. Commit
  `9cf0e12ca`.
  look-back: before trusting the M11 killer I checked the many-to-one test's
  move ORDER (dominant listed first — the always-overwrite mutant does fail
  it); an order flip would have made that killer vacuous.
- [x] Step 5: DONE — radon avg A (3.24), worst B(7), no D/E; vulture ≥80: 0;
  bandit ≥Medium: 1 × B608 in `checker.py::_report_probe` — PRE-EXISTING
  (f5a, `59357933f`), an `int` run-id composed into a probe STRING, no
  reachable injection: recorded, no fix; `uv run pip-audit` → No known
  vulnerabilities; gitleaks over `876952b52^..HEAD` → 28 commits, no leaks
  (BLOCKING gate green). tighten-types/try-except ran at Execute
  (`d08a9ffe1`) over the whole diff; this stage's delta (ConflictingClaim)
  is narrow-caught and fully typed. Pre-mortem risk noted for the owner
  table: `skills_opened` is pinned to the CLI's stream-json event shape — a
  CLI upgrade would zero the opened-counts silently until f7b's comparison.
  look-back: checked B608's origin commit before dismissing it as inherited.
- [x] Step 6: DONE — all six reviewers dispatched on the phase range with the
  sha list + expected HEAD, `model: sonnet`, mutators in isolated worktrees
  with `PG_TEST_NS`; findings processed one at a time per
  `receiving-code-review`. FIXED: runner timeout now SIGKILLs the process
  GROUP + logs (the parent-only kill MEASURED live: the first, mis-designed
  test sat ~30 s in a 1 s-timeout path while the child's sleep ran out);
  non-zero exit carries the stderr+stdout tail ON the error field;
  `Answer.__post_init__` + `Move.__post_init__` + `_claims` self-duplicate
  dedup; `is_home_skill` DELETED (this phase removed its LAST production
  caller — the spec's "still exists for its other callers" was a lie, ruler
  §1); the `_HOME_SKILL_SQL` comment block reunited with its constant;
  plan-section tags (A*/C*/T*/grill/§C8) swept out of production comments —
  EXCEPT the applied migration 009, whose file is immutable;
  `retired.json`/README/spec no longer claim the runner reads the retired
  list. PUSHED BACK with reasons: `MigrationReport.dry_run` field (no
  consumer — YAGNI), home-skill naming sweep (deliberate T8 scope), Cyrillic
  owner quotes (established convention). DEFERRED: Category StrEnum →
  repair 1217. HARVESTED by cherry-pick: simplifier `e9d4ae780` →
  `025a04e99` (one conflict resolved; `_PASSPORT_CLASSES_SORTED` hoist);
  test-analyzer `404a9f441` → `b82d09ea3` (kind-boundary + re-parenting
  mutation-gap killers, `ask()` outcome tests) + reconcile `928009d41` (its
  worktree predated the fail-loud fixes, its exit-format assertion pinned the
  old contract). Fix commit `96347e130`.
  look-back: the harvested tests were run against CURRENT code before
  committing — that is what caught the stale exit-format assertion; the
  worktree copies were removed only AFTER both cherry-picks landed
  (the commit gate blocked one commit until the second copy fell — correct).
- [x] Step 7: DONE — after ALL fixes: `uv run pytest tests/` → `10048 passed,
  7 skipped, 1 xfailed` (+10 tests over Execute's close); ruff + format
  clean over all 14 post-work-changed Python files; mypy prod Success;
  `mypy tests/` errors = 24 = ceiling (+0). Dry symbol shards regenerated
  LAST — every diff was the volatile `generated:` header only (tooling/ is
  not sharded), reverted per the skill; shard lock `test_build_symbols.py`
  10 passed.
  look-back: read the shard diff before `git checkout --` — blind checkout
  after a regen is how a real content drift would be erased.
- [x] Step 8: DONE — fixes were committed incrementally at their steps
  (`9cf0e12ca` · `96347e130` · `025a04e99` · `928009d41`); the baseline
  final state landed as `a190c9749`. The owner-assigned baseline work:
  haiku topped up 64→80/80 scored (48 correct, 60.0 %, all misses
  under-triggers, zero false fires); sonnet pushed 14→37/80 across
  append-only passes against a persistent transient-failure wall; opus never
  started (one model at a time). The owner CLOSED the remaining top-up
  2026-08-19 in chat («давай удалим вообще эту работу и закончим пост
  ворк»), superseding his 2026-08-18 assignment; `baseline/README.md`
  rewritten to the final state.
  look-back: both owner decisions (the assignment AND the close) are quoted
  in the README so neither the partial state nor the stop reads as the
  session's own choice.
- [x] Step 9: DONE —
  citation-sweep: f7a plan + f7a design + f7a hand-off → 1 external hit repointed (the f7b design's precondition header)
  — grep across docs/ .claude/ ai/ apps/ libs/ tooling/ found that ONE
  external hit, repointed to the phase's commit range + `git log` before
  deletion; all other hits were
  the deleted set citing itself or the backlog row deleted with it. Deleted:
  the three files + the f7a backlog row. f7b backlog row retargeted (Design
  DONE `cf33fe736` · NEXT: Plan · baseline-final note · hand-off path). f7b
  hand-off SEEDED (`selfheal-f7b-skills-move.md`, ticks no stage, NEXT:
  Plan) with every carried claim re-verified at seed time (restore point
  `2101ccd` present in `~/.claude` git · 13 workspace dirs · baseline
  numbers from the committed JSONL · ConflictingClaim green) or tagged
  re-derive-at-Plan. Orphan sweep: every file in plans/ + handoff/ has a
  backlog reference — 0 orphans. Worktree sweep: both `agent-*` copies
  removed at step 6; branches `worktree-agent-a64b2e735d0320fc9` /
  `worktree-agent-a4ac81cc46ad1201c` deleted AFTER harvest equivalence
  (cherry-picks `025a04e99`/`b82d09ea3` verified in master by symbol grep +
  green suite) — not silent: recorded here and in the owner table.
  Observations journaled this session: 2 (repairs 1216, 1217). No deploy.
  look-back: the sweep caught a citation I would have missed writing from
  memory — the f7b design's header named the f7a design FILE, not the phase;
  files scheduled for deletion must be grepped as FILENAMES, not as topics.
