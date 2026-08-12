# Ledger — selfheal-hook-shadow EXECUTE (2026-08-12)

Session: main context only; ZERO subagents for the work. The ONE dispatch was the zero-context
WORDING READER the door contract mandates for a rule edit (`process.md` §Hard boundaries
EXCEPTIONS) — read-only, `[sonnet]`, asked only «что двусмысленно?».
Plan: `docs/development/plans/2026-08-12-selfheal-hook-shadow-plan.md` (read IN FULL).
Design: `docs/development/plans/2026-08-11-selfheal-hook-shadow-design.md` (read IN FULL).
Baseline confirmed before the first edit and re-confirmed at the end (plan §8): the suite is
1-failed (`test_skill_size_drift`, repair 815) and `battery-b` scenario 4 is RED (repair 817);
every claim below means «that, and nothing else».

## Step ledger

- [x] Step 1 (executing-plans): DONE — plan + design read in full, then critically reviewed
  against the live tree BEFORE any code. Three plan defects were found and the plan was
  AMENDED FIRST, each in its own commit (`2e518e9dd`, `5778d1a27`) as §5 requires: (1) T1's
  «`set -uo pipefail` at the top» of a SOURCED lib — its own stated reason condemns it, and a
  probe proved a caller dies with `unbound variable` + exit 1, i.e. the gate silently stops
  gating; (2) T1's scenario 2 did not pin the `|| true` its Definition of Done claimed (a
  failing `.` is `set -e`-exempt) — split into 2a/2b, and 2b fails without the clause; (3)
  T6's «carry every lib you source» rule, read literally, made every bundle ship a copy of
  the dispatcher, which the enforce swap would install over the live one — invariant I8
  breached through the back door.
  look-back: I re-read the plan's task graph against `git log` before starting — no task was
  already done, so nothing was re-run. What I nearly missed: the plan's §8 baseline is the
  thing that makes every later «green» claim readable, so I measured it myself (suite +
  all 8 batteries) instead of trusting the number.
- [x] Step 2 (TDD, per task): DONE — every task RED first, for the right reason, then GREEN.
  T1 battery-shadow: 7 FAILED before the lib existed. T2 guards: `KeyError`/assert before the
  manifest flags. T3: `assert 'unset' == '1'`. T4: `assert 7 == 8` + `ValueError: commit_sha
  only lands on a fixed repair`. T5: `AttributeError`. T6/T7/T8: `ModuleNotFoundError` /
  `ImportError` (the exempt new-module case). T9-T15: each named test failing before its
  code. NON-VACUITY was PROVEN, not assumed, on the four riskiest: the stanza without
  `|| true` → scenario 2b exits 1 (control run); the lib with a top-level `set -u` →
  scenario 14 dies (control run); `_enforce_swap` with the `old_sha` check disabled → its
  test reds (mutation); the post-swap revert removed → its test reds (mutation).
  DRY in-flow: no third duplicate appeared. TWIN CHECK — see Step 4.
  Naming checked against the `dry` glossary: `shadow_lane_for` (map value→value),
  `validate_bundle` / `evaluate_rung` (guard/validate shape), `build_candidate_hooks_dir`
  (build a surface), `shadow_lease_roots`, `parse_shadow_events`, `sha256_of`, `commit_paths`
  — every new public symbol carries a one-line EN docstring in the same commit.
  look-back: what I missed on the first pass was the RED-fixture rule applied to my own
  battery — scenario 2 «passed» before AND after the lib, so I proved it against a control
  instead of trusting the green.
- [x] Step 3 (verification-before-completion): DONE — every proving command run FRESH, FULL
  and UNPIPED, its exit code read. LIVE-FIRE probe (`process.md`, MANDATORY for this hook
  class — the stanza reads `$0`): a real `git status` through all 8 Bash-matcher hooks and
  real Write+Edit calls through the Edit|Write pair completed with no stray output; with a
  throwaway verbatim bundle installed for `block-dangerous-git.sh`, two real Bash firings
  each wrote exactly ONE `"verdict":"agree"` line to
  `/root/clinic-bot/.git/hook-shadow/events.jsonl` (`tool":"Bash"`, this session's real
  `sid`, `cand_ms` 109 and 110); after removing the bundle a real firing wrote ZERO. The
  `--admit` probe proven BOTH ways on the live tree: exit 1 «no candidate bundle» for all
  three pilots, exit 0 «ADMITTED» against a valid bundle. T3's DoD verified by hand: a
  hand-run `battery-c.sh` (rc=0) with a live bundle installed wrote ZERO events.
  look-back: the one surprise I chased to root cause rather than patching — the repair loop
  died with `FileNotFoundError` in every sandbox test after T12, because it read the battery
  manifest unconditionally; the fix is the `sweep_all_batteries` precedent (degrade to «no
  hook is on the lane»), not a try/except around the call site.
- [x] Step 4 (checkpoint commits): DONE — 14 commits, each a single green task with an
  EXPLICIT pathspec (never `git add -u`), T1+T2 sharing one as the plan measured.
  radar: 0 pair(s) — and the radar's file list was legitimately EMPTY, so it was NOT run:
  `git diff --name-only --diff-filter=d f4c27dafd -- 'apps/*' 'libs/*'` returns 0 files (this
  phase changes nothing under `apps/` or `libs/`), and the skill forbids running jscpd on an
  empty list because a bare invocation scans the whole CWD instead.
  TWIN CHECK — TRIPPED, and both twins EXTRACTED in their own commit (`8f7f91c19`): trigger
  (b), `grep -rn "def <name>"` over the phase's own new symbols, hit a SIBLING module twice.
  T9 wrote `_sha256` in `shadow.py` and T11 wrote `_sha256_of` in `hook_repair.py` — the same
  function born twice inside one phase, invisible to the Design/Plan reuse probe by
  construction; likewise the stage-and-commit helper (`_git_commit` vs `_commit_paths`). Now
  `shadow_bundle.sha256_of` and `worktrees.commit_paths`, one home each. Neither was left
  «for Post-work». No other task tripped either trigger.
  look-back: I ran the twin grep at the END rather than per-task, which is why the pair lived
  across four commits before extraction — the check works, my timing of it did not.
- [x] Step 5 (divergence): DONE — three plan amendments, each committed BEFORE the code it
  governs (Step 1). Two further deviations are recorded IN this ledger rather than the plan,
  because they are implementation detail the plan implied but did not spell out:
  `BatteryEntry` gained the manifest's `shadow` field (the plan's own `shadow_lane_for`
  signature requires it, default False = fail-closed), and `PrescriptionFacts` now carries
  `shadow_lane` and is passed to the VERIFIER launch too — `build_verifier_launch` breached
  PLR0913 (9 > 8) otherwise, and one bundle read by both roles is the better shape anyway.
  No file outside the plan's named set was touched.
  look-back: I checked whether either deviation needed the owner (§5 «config / deploy / deps /
  security»); neither does — both are internal signatures inside the plan's own files.
- [x] Step 6 (self-audit): DONE — `tighten-types` and `try-except` run over the phase's diff.
  `tighten-types` found one dead field (`ShadowLegSummary.ingested`, never set — the ingest
  leg returns its own count) and it is gone. `try-except` found the real one: the shadow event
  parser caught `json.JSONDecodeError, KeyError, ValueError, TypeError` around a call to a
  LOCAL function, so a bug inside the parser would have been counted as a torn line and would
  have silently shrunk the rung's window — the ladder would then promote on a sample it never
  read. `_parse_event` now reads every field with `.get()` + an explicit guard, raises
  ValueError alone, and a `TypeIs` narrows the verdict out of foreign JSON (`898769d41`).
  Not a mechanical move, so `/prove-pure-move` does not apply.
  DOC SKILLS: `harden-skill/spec-template.md` read IN FULL and its «100%-match gate» run item
  by item → `docs/system/tooling/selfheal.md` gained the «Hook shadow ladder» section (every
  cited `file.py::symbol` re-grepped and present, `## Files` footer + migration 008 + the
  eighth battery added). `harden-skill/hooks.md` read in full before the first hook edit.
  `user-template.md` and `brain-template.md` do NOT apply: the machine has no manager-facing
  surface and no prod brain (the spec's own «Screens ↔ files» line says «The machine has no
  UI»).
  RETIRED-BEHAVIOUR SWEEP: this phase RETIRED nothing — it added a lane beside the existing
  direct-edit flow, which stays byte-identical for a `shadow: false` hook (pinned by
  `test_battery_admits_is_unchanged_for_a_shadow_false_hook`). Marker phrases swept anyway,
  since the door prose could have gone stale: «battery-gated» (3 hits — `CLAUDE.md`,
  `process.md`, `selfheal.md`, all still TRUE and deliberately kept, since the row is
  drift-locked across six sites) and «seven battery» (1 hit in the spec → now «eight»).
  look-back: the sweep is the step I would have skipped as «nothing retired» — running it
  anyway caught the stale «Seven live in tooling/selfheal/batteries/» sentence.
- [x] Step 7 (finish): DONE — this ledger, then the hand-off + backlog row in their own
  commit. Suite: `uv run pytest tests/` → 1 failed / 9935 passed / 7 skipped / 1 xfailed —
  the one pre-existing failure of §8's baseline. `uv run mypy apps libs main.py` → Success,
  683 files. `mypy tests/` → 26 of a ceiling of 26 (this phase added ZERO; two it introduced
  mid-flight were found and fixed before the commit). Ruff clean over every file the phase
  touched. Batteries: 7 green + `battery-b` red on scenario 4 only (repair 817, pre-existing).
  look-back: I re-read §8's baseline line by line against my final numbers rather than
  against memory — 9935 vs the 9851 of the baseline is +84 new tests, and the ONE failure is
  the same one.
