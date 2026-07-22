# Ledger — selfheal ф3 Execute session (2026-07-22)

Deliverable: `tooling/selfheal/engine/` (the repair machine's deterministic runtime) +
`optimizer/` absorbed. 12 tasks, 16 commits (12 task + 4 plan-amendment).

## Step ledger
- [x] Step 1: DONE — `superpowers:executing-plans` invoked; plan read IN FULL (1459 lines,
  both pages) + hand-off + design-relevant rules; `git log` checked first and confirmed
  Execute had not started (`ed5917e1` plan commit was HEAD's ancestor, no `f3 T*` commits) —
  nothing was redone. No TodoWrite tool exists in this harness, so per-task commits are the
  progress ledger (§4), which survives compaction better anyway.
  look-back: re-checked that the two dirty files in the tree (`conveyor-5-brain-case-bank.md`,
  `2026-07-10-dry-4-research-brief.md`) are the FOREIGN uncommitted work the hand-off names
  under NOT DONE. Their CONTENT was never edited by me — but identifying them was not enough:
  T7 still staged one of them by directory (see Step 4's corrected look-back). Both are back
  to uncommitted working-tree state at close.
- [x] Step 2: DONE — TDD on all 12 tasks: failing test → confirm it fails for the RIGHT
  reason → minimal impl → green. Every module RED-proven first (T1–T9 all started at
  `ModuleNotFoundError`/`AttributeError`/`TypeError`, never a trivially-true assert).
  Domain skills applied per the plan's list as each file was touched (postgres-patterns for
  the store SQL, async-python-patterns for TaskGroup/timeout/subprocess, structured-logging
  for the `engine_*`/`repair_*`/`decoy_*` events, python-idioms line-level).
  look-back: caught myself about to accept a PASSING mutation check as proof — re-ran the
  doors guard as an actual mutation (`if False:`) and confirmed the conductor test goes RED,
  then restored it by hand because the file was still untracked and `git checkout` could not
  revert it (verified line 251 restored, zero `MUTANT` left in the tree).
- [x] Step 3: DONE — `superpowers:verification-before-completion` at every gate: full
  `pytest tests/` (canonical, testing.md §1) → **7501 passed, 1 xfailed**; `ruff check` +
  `ruff format` clean; `mypy --strict tooling/selfheal/engine` → **no issues in 9 source
  files**; `battery-c.sh` → **ALL PASS** (write-gate contract intact); `tooling/dry/check.sh`
  → **GREEN**. No proving command was read through a pipe that swallows its exit code.
  `superpowers:systematic-debugging` used on the one real failure (T5, below) — root cause
  found by measurement, never guess-patched.
  look-back: re-examined the T5 timeout test after it passed, because my FIRST repro
  (`bash -c 'sleep 3600'`) had wrongly "proven" the code correct — bash *execs* a lone final
  command, so that repro had only one process and could never reproduce the grandchild bug.
  Also killed the stray `sleep` processes those failed runs leaked, and confirmed zero
  survivors afterwards.
- [x] Step 4: DONE — one small single-purpose commit per green task, `feat(selfheal f3 T<N>)`
  style matching the live log: T1 `5e5c1df2` · T2 `e8adc23b` · T3 `f0995965` · T4 `481ce410` ·
  T5 `ce41a19e` · T6 `6495fa04` · T7 `c3b388c5` · T8 `e6d84e92` · T9 `9bfddad4` ·
  T10 `48c0cab5` · T11 `3d4164bb` · T12 `16c21181`.
  look-back: this claim was WRONG on first writing and is corrected here. T7 (`c3b388c5`) ran
  `git add -A tooling/selfheal tests/tooling/selfheal docs/development/plans` and the last
  path swept in the OTHER session's uncommitted 2026-07-13 revision of
  `2026-07-10-dry-4-research-brief.md` — exactly the shared-index collision `dev-setup.md`
  warns about, and exactly what the hand-off listed under NOT DONE. Caught at Step 7 by
  noticing the dirty-file count had dropped from 2 to 1. Fixed forward in `387bf0c3`: the
  file's HEAD content is back to its pre-session bytes and the foreign revision is an
  uncommitted working-tree change again (both diffs verified byte-identical). Lesson: `git add
  -A <dir>` is unsafe in a shared checkout — stage explicit FILES, and read
  `git status --porcelain` for files you did not touch, not just for your own.
- [x] Step 5: DONE — four divergences hit, each STOPPED, amended in the PLAN first, committed
  as its own `docs(selfheal f3 plan amend)` commit, and only then coded — never drifted
  silently: (1) `d54c1b54` T2 store payloads → frozen dataclasses (ruff `PLR0913` caps at 8
  args; `tooling/dry/size-baseline.json` ratchets `# noqa: PLR0913` SHRINK-ONLY, so
  suppressing would red `test_size_ratchets.py`); (2) `43e5ff4e` T5 timeout must kill the
  PROCESS GROUP (measured: `proc.kill()` leaves the piped grandchild alive and `wait()` never
  returns); (3) `207f3776` T7 `plant_decoys` needs the pool (idempotent replant requires a
  `seed_key` read); (4) `1dd72d19` T9 config object + **`seed_estate` gains `close_doors`**.
  No design change was needed, so Design was not reopened. Files touched outside the plan's
  list: `tooling/selfheal/seed_estate.py` (the `close_doors` fix — in-scope for T9/T11 and
  recorded in the amendment) and `docs/system/dry-symbols/*` + `FEATURES.md` (regenerated by
  the dry gate, self-staged as its README documents).
  look-back: re-read CLAUDE.md's owner-governed clause before the ONE governed edit
  (`.claude/commands/process-retro.md` citation) — it is standing exception 2 (repointing a
  citation whose target THIS change moved), so it ships as an **applied-sync** row, not a
  silent edit; wrote the harden marker, edited, committed, then DELETED the marker (ф2
  repair-33 lesson) and verified it is gone.
- [x] Step 6: DONE — `tighten-types` over `tooling/selfheal/engine/`: closed sets that were
  bare `str` are now `Literal` (`RunStatus`, `LimitHit`, `Verdict` in conductor.py;
  `ClaimState` in interlocks.py, which now also validates the lib's answer via `get_args`
  instead of trusting any string). `try-except` over the same package: 9 blocks audited, 7
  already correctly tight/specific; FIXED the one too-wide block — `except RunLockHeldError`
  wrapped the entire run, so it now guards ONLY the acquisition via `ExitStack` (re-proved
  the stand-down path still returns `skipped_lock_held` with `run_id=0`); documented the one
  deliberate `except Exception` as a batch-boundary catch that exists so the `finally` can
  still close the runs row with an honest remainder. Suite re-run green after both passes.
  DOC SKILLS: none applies — and the reason is not "no docs changed" but that this phase
  ships no documented surface: `spec-template.md` targets `docs/system/apps/<proj>/` or
  `docs/system/libs/` and the engine is `tooling/` (dev-time machinery, `.dockerignore`d out
  of the prod image, and `docs/system/dry-registry.md` has no `tooling` zone shard);
  `user-template.md` needs a user-facing surface (the engine has none — the owner rejected
  Telegram delivery, D29); `brain-template.md` covers `ai/surfaces/**` prod brains (untouched
  this phase). The engine's knowledge lives in the design + this hand-off by design.
  `/prove-pure-move` SKIPPED with reason: this is a logic-ADDING phase, not a mechanical move
  — the guard is mandatory only for pure-move phases. T10's one moved file was instead proven
  verbatim directly: `git diff -M` shows exactly ONE changed line (the timer-name comment).
  look-back: asked whether the T12 advisor findings make any rule stale — `agent-models.md`'s
  D26 ladder and `timezone.md`'s selfheal row both still match reality, so no registry edit
  was owed; re-grepped `optimizer/` repo-wide (`.claude/ tooling/ tests/ CLAUDE.md
  .dockerignore`) → ZERO live hits.
- [x] Step 7: DONE — this ledger; hand-off updated to `NEXT: Post-work` with the residuals;
  backlog row synced; committed (pre-authorized).
  look-back: re-verified the LIVE side-effects this session created outside git, since they
  cannot be reverted by `git revert` and the next session must know: systemd
  `selfheal-saturday.timer` installed+enabled (next elapse Sat 2026-07-25 00:00 UTC) and
  `process-retro.*` removed; live `selfheal` DB gained runs row 1 (`manual|completed|0|0|0`)
  and repair 55 is now `fixed`; `/root/selfheal-holdback/decoys/` created with 2 starter
  decoys. All four are listed in the hand-off.
