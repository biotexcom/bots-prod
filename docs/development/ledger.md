# Ledger — dry-3-fix Execute session (2026-07-12)

## Step ledger
- [x] Step 1 (Start): DONE — `superpowers:executing-plans` invoked; plan
  `2026-07-12-dry-3-fix-plan.md` read WHOLE (both pages); `git log` checked — no
  Execute commits after `2b8427c9`, resume point = T1; 20 todos built (T1–T19 +
  finish); house rules override the skill's worktree/subagent/branch sub-steps.
- [x] Step 2 (TDD per task): DONE — `superpowers:test-driven-development` invoked and
  applied to every task. RED proven each task (T1 `KeyError: 'apps/demo/templates.py::
  DemoTemplates.render_prompt'`; T13 `UnicodeDecodeError` under the pinned 4-var
  C-locale env; T17 5 Cyrillic offender files; T8 dead hatch rc 0 today; T10
  `ImportError: Pair`; …). №25/26/27 top-ups explicitly GREEN pins per plan T16
  Step 7 — no false RED forced. Every new public symbol carries a first-line
  docstring in the SAME commit (W4 ratchet green on every commit); names checked
  against glossary (`has_scan_roots` / `run_git` / `canonical_stems` /
  `check_generated` / `render_violation` — canonical verb shapes).
- [x] Step 3 (Verify before done): DONE — every task's proving command run FRESH with
  output read: per-task pytest + full `pytest tests/tooling/ -n auto` per commit
  (108 → 157 tests); `tooling/dry/check.sh` GREEN after T5, T8, T17 and at finish.
  The one surprise (mypy rejecting the plan's Protocol form) root-caused via live
  scratch probe (`superpowers:systematic-debugging` — protocol ATTRIBUTE members are
  invariant), never guess-patched, never a test edited to green.
- [x] Step 4 (Checkpoint commits): DONE — one commit per task: T1 `57c09b82` ·
  T2 `1056ea2e` (baseline ONLY, **1222 ids exact**) · T3 `c2aa152c` · T4 `c37e2b60` ·
  T5 `2f968dc7` · T6 `feeeac40` · T7 `430ca5e6` · T8 `ac0612f5` · T9 `64416898` ·
  T10 `1aa0bdc8` · T11 `aef62f18` · T12 `ca072ad5` · T13 `315e6692` · T14 `3f97a2c6` ·
  T15 `0d9533c9` · T16 `bad46389` · T17 `9cde46fc` · T18 `062d15df` · T19 `f55c7b53`
  (+ plan amendment `6fa7185f`, gate ride-along `fdf5d388`). T1→T2 committed
  BACK-TO-BACK per clarify #1 — the W4 transient red existed only between them.
- [x] Step 5 (Divergence): DONE — ONE plan divergence found and handled by the book:
  clarify-#4's "callable ATTRIBUTES typecheck under mypy --strict" pin is WRONG
  (mypy dict-item + assignment errors pasted in session; method members proven in a
  scratch probe incl. dict-literal context). Plan amended FIRST and committed
  (`6fa7185f`), THEN the code. No design divergence. No un-named files touched —
  the dry SKILL.md / dev-plan SKILL.md / testing.md edits are plan-named and
  owner-authorized (design v2 header, Q3 fork).
- [x] Step 6 (Pre-hand-off self-audit): DONE — `tighten-types`: mypy `--strict` green
  on all 33 tooling files, zero `Any`, only 5 casts all at the single JSON parse
  boundary (deliberate — owner Q4 schema-per-tool pin); no edits. `try-except`:
  5 blocks audited (gate ValueError parse, radar external-state tuple with
  `jscpd_version` OUTSIDE the try, griffe domain exception, ast SyntaxError skip,
  prune's own RuntimeError) — all tightly scoped, no masking; no edits. Suite re-run
  green: `pytest tests/apps/call_bot/ tests/libs/ tests/apps/potential/
  tests/tooling/` → **5514 passed, 1 xfailed, 18.9 s**; gate GREEN fresh. NOT a
  mechanical-move phase → `/prove-pure-move` N/A. Knowledge-sync: the feature IS the
  dev tooling — its docs are `tooling/dry/README.md` (synced T8/T17/T18) + the `dry`
  skill (synced T17); tooling has no system spec / manager skill / brain (not a bot
  surface) — `dev-system-spec`/`dev-manager-skill`/`dev-ai-brain` N/A.
- [x] Step 7 (Finish): DONE — all 19 tasks shipped, cut line NOT used (plan
  recommendation followed); this ledger; hand-off updated to `NEXT: Post-work` +
  backlog row synced; commit staged and committed in SEPARATE Bash calls.

## Key evidence for review
- Merge commit `1056ea2e`: exactly **1222** undocumented ids (estimate ~1224);
  `schema 1`, `hatches_previous: 0`; commit touches ONLY baseline.json.
- Per-shard stats after T1 (total 1908 symbols, was ~1238): ad_telegram 35 (doc 1) ·
  call_bot 326 (184) · lab 160 (76) · libs 434 (189) · potential 935 (146) · qa 18 (2).
- T15 mutation witness: `_SCAN_ROOTS → ("libs",)` fires
  `AssertionError: engine 197 vs ruff 1668 — partial blindness?` (NOT committed).
- Ruff D1 live count 1668; band ratio ≈ 1222/1668 ≈ 0.73 (inside 0.2–5.0).
- process-observations rows appended this session: 0 (honest zero — the wrong
  clarify-#4 pin is a PLAN artifact defect, recorded in the plan amendment commit,
  not a rule/skill defect).
