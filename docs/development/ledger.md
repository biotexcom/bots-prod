# selfheal-f7b — skills move — Post-work ledger

Phase range gated: `a6f5802a3..41450edfe` at step start; Post-work's own
commits: `41450edfe` (step-4 hardening) · `b25a1e890` (harvested simplifier) ·
`011c8e103` (step-6 findings). Session model: Fable, ultracode OFF (stated to
the owner in chat before work, per `agent-models.md`).

## Step ledger

- [x] Step 0: DONE — two consecutive full runs: `uv run pytest tests/` →
  `10032 passed, 7 skipped, 1 xfailed`, exit 0, twice. No module flaked this
  phase (Execute's two reds were root-caused promise changes, not flakes), so
  the targeted ×3 re-run clause did not trigger. Anti-reward-hacking test-diff
  read: 2 new guard files/tests, 1 deliberately rewritten promise
  (knowledge-category, owner-sanctioned), 3 test files deleted WITH their
  retired production code (B6 trigger-bank retirement) — no weakened assertion.
  look-back: re-checked whether the deleted trigger-runner tests covered
  anything still alive — `git show --stat 83b7dadd9` shows runner + banks +
  tests died together; nothing orphaned.
- [x] Step 1: DONE — `uv run ruff check --fix` + `format` on the 4 surviving
  changed .py files: "All checks passed!", 4 unchanged. `uv run mypy apps libs
  main.py` → Success, 682 files.
  look-back: the deleted files cannot be linted; `tooling/` is not a
  maintained mypy surface (testing.md §Mypy scope) — nothing skipped silently.
- [x] Step 2: DONE — triggers checked against the full phase diff (0 files
  under `apps/ libs/ db/` or webapp code): `/db-audit` NOT triggered ·
  `/mock-sync` NOT triggered · `/e2e` NOT triggered · `/perf` NOT triggered.
  Doc-artifact re-verify TRIGGERED for `docs/system/tooling/selfheal.md`
  (spec-template gate): every cited symbol re-grepped and found
  (`_evaluate_breaker_leg_b`, `retro.py::breaker_leg_b`,
  `test_the_breaker_has_exactly_one_leg`, the five home-lane files —
  `home_files.py`/`migrate_passports.py` at `tooling/selfheal/`, the rest at
  `engine/`), decoys.py confirmed deleted with zero callers, part counts
  61/51/56/83 confirmed on disk, zero home paths inside the groups.
  user-template/brain-template NOT applicable (no manager skill, `ai/**`
  untouched).
  look-back: the spec's line-295 file list is bare names in two directories —
  initially misread as a dead citation; the spec's own map table (lines
  36/678) carries the full correct paths.
- [x] Step 3: DONE — `bash tooling/dry/check.sh`: ast-grep OK (canary hit) ·
  rule-tests OK · jscpd self-test OK · jscpd gate 40 pairs, 0 new, 0 healed ·
  registry OK · size ratchet OK (all four counters at ceiling) · symbols
  --check OK (7 shards) · symbols ratchet OK. delta read: 0 new symbols, 0
  card candidates. Probe cross-check: no new radar pairs (recorded NEITHER hit
  nor miss — no sample to score). hatches: 0 (was 0, +0) — no owner-proposal
  line. Cards freshness RED: 63 stale — INHERITED, proven by the same
  `cards_freshness --check` at pre-phase `a6f5802a3` in a temp worktree
  printing the identical `63 stale`; already journaled by f7a's Post-work as
  repair 1216 (still `proposal`), so no duplicate row was filed; proceeded per
  `.claude/rules/selfheal.md` §Inherited RED. Do-or-drop sweep: all three
  `### dry` backlog rows younger than 1 month (2026-08-03/07-28/07-27) —
  nothing to execute or drop.
  look-back: almost re-journaled the stale cards before querying the DB —
  the search for existing rows (`red_evidence ILIKE '%stale%card%'`) is what
  prevented a duplicate that would have stamped 1216 `recurred`.
- [x] Step 4: DONE — no services in the diff, so the analysis targeted the
  phase's one new pure function: manual mutation analysis of
  `_joins_two_emoji` found 3 uncaught flips (all→any, empty-edge→True,
  VS-strip removal); 3 controls added and EACH mutation applied + observed RED
  + reverted (probe runs: `1 failed` each). One hypothesis property test added
  (non-emoji text around U+200D is never carved out). Committed `41450edfe`;
  module 29 passed.
  look-back: the first mutation probe was reverted with `git checkout --`,
  which also destroyed the uncommitted step-4 edits — re-applied, and probes
  2–3 ran against a scratchpad backup instead. Habit fix: never probe
  mutations in a tree holding uncommitted work.
- [x] Step 5: DONE — per-file audit steps had ZERO production surface (no
  `apps/ libs/` files in the diff; the audit skill scopes complexity/vulture/
  bandit/types/try-except/pre-mortem to production code) — stated, not
  skipped. Repo-level: `uv run pip-audit` → "No known vulnerabilities found";
  gitleaks over `a6f5802a3^..HEAD` → 2 findings, BOTH verified false
  positives: the Telegram Mini App Ed25519 PUBLIC verification keys in
  `building-webapps/webapp-testing.md:102-103`, confirmed against
  core.telegram.org/bots/webapps (fetched 2026-08-20, exact hex match for
  test + production keys) — published constants, not secrets; no rotation, no
  removal. Full-history sweep not run (periodic owner item, not this gate).
  look-back: the security verdict was verified against the live vendor page,
  not memory, before calling it a false positive.
- [x] Step 6: DONE — six reviewers dispatched on `a6f5802a3..41450edfe`, all
  `model: sonnet`, explicit sha list + expected HEAD each; mutators
  (code-simplifier, pr-test-analyzer) in isolated worktrees with
  `PG_TEST_NS=<agent>`; read-only reviewers in the shared tree. Yield: 17
  distinct findings. FIXED 14 (commit `011c8e103` + harvested simplifier
  commit cherry-picked as `b25a1e890`, equivalence proven by `git cherry` →
  `-`): ZWJ carve-out narrowed to the four owner-approved pairs (℗‍™ live
  repro confirmed), knowledge-category equality + 2 parametrize rows,
  frontmatter guard extended (str/multiline/1024-cap) + RED fixture, loud
  triggers assert, 3 new guards (same-file anchors · bare part mentions ·
  index↔disk parity) each with a RED fixture — the anchors guard caught the
  live pre-split TOC in `ios-components-tables.md` (11 dead anchors, removed
  per plan N3.3) and the mentions guard caught 3 carve-time renames
  (css-tokens/compatibility-table/streams-pubsub → repointed), comment
  accuracy fixes (244→four groups; vacuous-guard narrations to past tense
  with durable shas; harden-skill/dry link attribution; spec Files list
  dropped deleted decoys.py). JOURNALED 2 (inherited, not this phase's):
  repair 1236 (estate scan's UnicodeDecodeError skip hides a poisoned file
  behind one invalid byte — pre-existing f1 branch), repair 1237 (two
  prod-brain SKILL.md unquoted-YAML frontmatter — door_brain closed).
  DECLINED 1 with reasoning: a missing blank line in the plan doc this
  session deletes. Ledger-note only: `InvisibleHit.offset` NewType hardening
  (pre-existing `tooling/selfheal/sanitize.py`, style-level). Reviewer
  worktrees: simplifier's removed after cherry-pick harvest + branch deleted
  (`git cherry` equivalence first); pr-test-analyzer's auto-cleaned (it
  committed nothing — its one probe write was blocked by
  require-harden-marker.sh); `git worktree list` → main checkout only.
  look-back: what I missed first — the pr-test reviewer's worktree caveat
  (git-state tests false-failing) turned out moot since it reported no
  failures; and its Gap 1 (dead TOC) was verified in the MAIN checkout before
  fixing, not trusted from the worktree.
- [x] Step 7: DONE — after all fixes: `uv run pytest tests/` → `10042 passed,
  7 skipped, 1 xfailed`, exit 0 (10032 + 10 new Post-work tests); ruff clean
  on the four touched test files; `uv run mypy apps libs main.py` → Success
  682 files; `uv run mypy tests/` error count = 24 = the §28 ceiling exactly.
  Shard regen not needed: zero `apps/ libs/` lines moved (shards index
  production symbols only); check.sh's earlier header-only shard diffs were
  reverted per the volatile-header rule.
  look-back: re-checked the shard rule's reach — my edits were tests +
  markdown + docs, outside every shard's scope.
- [x] Step 8: DONE — Post-work fixes were committed at their steps
  (`41450edfe`, `b25a1e890`, `011c8e103`); nothing uncommitted remained at
  step 8 → no-op, as the skill allows.
  look-back: verified with `git status --short` → clean before closing.
- [x] Step 9: DONE — citation-sweep: 2026-08-18-selfheal-f7b-skills-move-design.md +
  2026-08-18-selfheal-f7b-skills-move-plan.md + handoff/selfheal-f7b-skills-move.md →
  0 external references (grep across docs/ .claude/ ai/ apps/ libs/ tooling/
  tests/; the only referrer was the f7b backlog row, deleted in this same
  commit). Deleted: the f7b plan + hand-off + backlog row + design (f7b is the
  design's ONLY phase — the skills-restructure phase 1 lived under its own
  doc). Orphan sweep re-run after deletion: every remaining file under
  plans/ + handoff/ is referenced by a backlog row. Worktree-branch sweep:
  zero `worktree-agent-*` branches remain (simplifier's deleted after
  `git cherry` equivalence proof); `origin/worktree-selfheal-eight-fixes` is
  fully merged into master but is REMOTE — deleting needs a push, which needs
  the owner's word → owner-proposal line in the report. Seeded the next
  phase: `docs/development/handoff/selfheal-f10-estate-lifecycle.md`
  (NEXT: Design — the f10 design doc is a SEED, `50ea9fce2`, not a completed
  stage; no stage ticked) + f10 backlog row status synced. `others/f7b/`
  scratch deleted with the phase (gitignored, no commit). Skill-creator
  order: verified, not redone — `5e12936cb` is exactly 4 one-line description
  edits, each one physical line of 986–1012 chars ≤ 1024, C4 union guard
  green in the suite; the 3-runs-per-query re-measure was deliberately NOT
  run (≈96 headless sessions from the shared Max 20x rate limit for ±1
  resolution on an instrument whose noise the hand-off already labels;
  structural verification + the guards are the evidence).
  look-back: nearly seeded f10 with NEXT: Plan off the design file's
  completeness — the seeding commit's own word ("seeded") and the missing
  hand-off settle it as Design.
