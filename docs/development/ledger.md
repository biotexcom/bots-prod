# Ledger — selfheal-f7a — custody tooling (Execute)

## Step ledger
- [x] Step 1: DONE — `superpowers:executing-plans` invoked; plan + design + f7b
  sibling read in full; 20 todos created; `git log` checked for already-done
  work (only Design/Plan commits present, so T1 was the true starting point);
  house rules applied over the skill's own (no worktree, no subagents, master).
  look-back: re-checked that the plan's task graph is topological before
  starting — it is; missed nothing at this step, but I did NOT re-read the f7b
  design in full (only §4/§5 as the hand-off directs), which is the correct
  scope and is stated here so nobody assumes otherwise.
- [x] Step 2: DONE — TDD on every task. RED proved by RUNNING it, with the
  exact message recorded in each commit: T1 `assert None == 'bigint'` · T2
  `TypeError: unexpected keyword argument 'parent_path'` · T3 `KeyError
  '.claude/skills/dev-plan/file-map.md'` · T4 `AssertionError: a live part
  under a retired head` · T5 `assert 'utility' == 'knowledge'` · T6 `assert 0
  == 1` · T8 `assert [] == ['.claude/skills/writing-python']` · T9 `assert 4 ==
  8` · T10 `assert None == 'slow'` · T11 `assert [] == ['docker-patterns', …]`
  · T12/T16/T18 ImportError (new module). Controls (T7, T14, T5's drift-lock,
  T3's prod-exclusion) were declared as controls and each proved non-vacuous by
  an inverted run.
  look-back: called TDD on every task, and the look-back caught THREE tests
  that were green for the wrong reason — T4's cascade (vacuous with
  `present=set()`), T14's slash-count (37/37, true on a heads-only walk), T7's
  fixture citing a file absent from tmp_path. All three were rewritten before
  commit and journalled as repair 1215. What I missed initially: I wrote T2's
  implementation before its third behaviour had a test, and corrected it by
  proving the DO-UPDATE control bites (`assert None == 2`) rather than leaving
  a test-after.
- [x] Step 3: DONE — every completion gate ran the proving command FRESH and
  UNPIPED, and the output was read. Final: `uv run pytest tests/` → 10038
  passed, 7 skipped, 1 xfailed. `superpowers:systematic-debugging` was used on
  the two genuine surprises rather than guess-patching: T6's two pre-existing
  failures (root cause = `_home_skill` fixture lied about seeding "as
  seed_estate seeds it"; the predicate was right, the fixture was fixed) and
  the T13 baseline failures (root cause = shared-rate-limit load, proved by a
  standalone retry succeeding).
  look-back: I did NOT pipe a proving command through tail/head for its exit
  code anywhere. One real miss: `tests/test_tree_walk_helper_drift.py` only
  went red in the FULL suite, not in the per-file loop — the lesson is the
  canonical command is `uv run pytest tests/`, and it is why that guard caught
  my raw `rglob` before it shipped.
- [x] Step 4: DONE — 26 commits, one per green task plus six fix/housekeeping
  commits, each with an explicit pathspec; `git show --stat` read after each.
  radar: **0 pair(s)** (last run over all 32 changed files under `tooling/*`
  and `tests/*` — the phase touches no `apps/`/`libs/`, so the skill's
  pathspec was adapted to this phase's real zone rather than left empty).
  Nothing to extract; nothing pre-existing merely moved.
  TWIN CHECK — triggers fired on T3 (`_part_seeds` called from two DEV loops,
  a "mirror" shape) and T18 (`_resolve` used in both directions): both are a
  SINGLE shared helper called twice, not two copies, so there was nothing to
  extract; verified by grepping each new symbol
  (`_part_seeds`, `orphan_parts`, `wants_passport_audit`, `migrate_passports`,
  `skills_opened`, `build_harness`, `UnknownArtifact`) across `apps libs
  tooling` — no sibling module defines any of them.
  look-back: `git show --stat` is what caught the stray harness symlink that
  rode into the T13 commit (fixed at its ROOT — the runner's default workdir
  now leaves the repo — in `451ad267e`). Without reading the stat I would have
  shipped a machine-specific absolute symlink into git.
- [x] Step 5: DONE — one divergence, amended in the PLAN before the code, in
  the same commit (`1a955b5bc`): T9 step 3 told me to flip
  `test_home_estate_audit.py:400` from `== 4` to `== 8`, which DEFANGS the test
  (it seeds a hardcoded 5 rows to prove "cap 4 bites"; 5 rows cannot
  demonstrate a cap of 8). The row count is now DERIVED from the cap. No file
  outside the plan's declared set was touched; `.claude/settings.json` was
  never opened.
  look-back: I checked for other places the plan's numbers had rotted and found
  T14's assertion and T18's predicted `repairs_repointed=1` (the real registry
  has 5) — both recorded in their commits rather than silently adjusted.
- [x] Step 6: DONE — `tighten-types` then `try-except` over the whole diff,
  committed in `d08a9ffe1`. tighten-types: mypy already Success on all six
  touched modules; one real tightening (`Answer.as_row()` →
  `AnswerRow` TypedDict, because that JSONL line is a cross-phase contract
  f7b compares against). try-except: four blocks audited, THREE narrowed —
  a generic `TypeError` dropped from a json.loads catch, a wide `except
  OSError` split so a broken pipe is not labelled "launch:", an `except
  KeyError` on `row["query"]` replaced by a membership check (it would have
  silently re-asked paid questions), and the CLI's `except ValueError`
  narrowed to a new `UnknownArtifact(ValueError)`.
  DOC SKILLS INVOKED: `harden-skill/spec-template.md` — READ IN FULL via Read
  and its 100%-match gate run — synced `docs/system/tooling/selfheal.md`
  (T19, `a50faa7cb`). `user-template.md` and `brain-template.md` do NOT apply:
  this phase ships no manager-facing behaviour and touches no prod brain
  (`ai/**` untouched — `git diff --name-only 876952b52..HEAD -- 'ai/*'` empty).
  RETIRED-BEHAVIOUR SWEEP: phrase list built MECHANICALLY from the `-` side of
  the phase's own diff — `is_home_skill` (as the checker's predicate) ·
  `PASSPORT_CLASSES` (as home_estate's home) · `rot_speed = EXCLUDED.rot_speed`
  · `home_skill_repairs_per_run` 4 · "4 per Saturday" · "crash barrier, not the
  working limit" · "their truth is our own transcripts". Each grepped
  case-insensitively across the diff, `docs/system/`, `.claude/rules/` and
  `tooling/`: ZERO stale hits. The only survivors are in `docs/development/**`
  cycle docs, which describe the change itself. `/prove-pure-move` SKIPPED —
  this is a logic-changing phase, not a mechanical move, so the guard is not
  applicable by its own rule.
  look-back: the doc sync is the step I nearly under-did — my first instinct
  was to patch the spec's caps line only. Reading the template in full is what
  surfaced the sentence T8 FALSIFIED ("repo skills stay in the git lane: their
  truth is our own transcripts"), which had to be rewritten rather than left
  standing beside a new paragraph contradicting it.
- [x] Step 7: DONE — all 20 tasks complete (T13 PARTIAL and honestly recorded
  as such, see the hand-off), suite green from Step 3, this ledger written,
  hand-off re-aimed at Post-work and the backlog row synced.
  look-back: re-checked that every DoD item has evidence in a commit body, and
  that the ONE unmet DoD (3 — the per-model baseline) is written as NOT DONE
  with the exact command that completes it, not softened into a tick.
