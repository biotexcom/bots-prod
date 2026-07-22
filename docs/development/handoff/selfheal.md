# Hand-off — selfheal-ф4 (Saturday)

**Backlog row:** `docs/development/backlog.md` → «### selfheal» → "selfheal-ф4 — Saturday".
**Design:** `docs/development/plans/2026-07-20-selfopt-bootstrap-design.md` (READ FIRST — §H
Saturday works, §I file deaths, D20-9, D23, D29, D30 numbering; ONE design serves all nine
phases, no further designs).
**Plan:** — not written yet.

## Checklist
- [ ] Plan · commit `<hash>`
- [ ] Execute · commit `<hash>`
- [ ] Post-work · commit `<hash>`

## WHAT this phase is
Make Saturday WORK end to end: rot checker (age+TTL+symbol-drift, 14-day grace) · package
mechanism per D23 (incl. the Claude Code CLI row + `kind=memory` rows; `/checkup` as second
unused-signal) · `/mock-sync` via a Sonnet agent · transcript miner → `metrics` (self-recursion
filters per D20-9) · retro absorption INTO Python (outcome stamps, 30-days-clean auto-holding,
veto-pattern demotion — owner button until the rules door opens) · records archive for OPEN
repairs (30-day `cleanupPeriodDays` guard, D29) · DB dump · systemd timer 03:00 Europe/Kyiv ·
file-accumulators die + repointing (with ф5, zero-broken-links guard) · report = DB rows only ·
spec `docs/system/tooling/selfheal.md` (§K — machine construction + "For the owner" section).

## LOCKED decisions (ф1–ф3 ones stand — never re-litigate)
- ONE design for all nine phases; the design doc lives until ф9's Post-work (D30).
- Limits are FROZEN (D22, `tooling/selfheal/engine/limits.py`); only the owner moves them.
- D26 model ladder: attempt-1 Sonnet (+`--advisor claude-opus-4-8` only for `meta.hard`),
  attempt-2 Fable, verifier always Sonnet, toolless, no advisor.
- The $10/run budget meters the REPAIR LOOP only; retro spend is read from
  `others/retro/<date>.json` and recorded on top (split accounting, owner word «делай»
  2026-07-22, commit `07c9aa65`).
- Doors are CLOSED today; reopening is the OWNER's alone (D27.2). The ф4 TRIAL is the first
  time a real fixer/verifier runs.
- Machine time is UTC end-to-end (D25); only the systemd trigger is 03:00 Europe/Kyiv.
- Decoy identity NEVER appears in the DB during a run (Post-work fix `31aff298`): planted rows
  carry a neutral `repair_class`/`seed_key`; the id file in the holdback is the only in-run
  record and `meta.decoy` the only post-hoc mark. Do not "clean up" the neutral naming.

## SCOPE of next step (Plan)
Zero-context TDD plan for the ф4 task list above, from design §H/§I/§J/§K + this file. The
engine (`tooling/selfheal/engine/`) is DONE and quality-gated — build on it, do not rework it.

## READ-FIRST
1. Design §H («Saturday works», line ~380) + §I file deaths + §J guard list + §K spec — the
   full ф4 contract.
2. `tooling/selfheal/engine/conductor.py` — the runtime ф4 extends: `_run_workload` order
   (estate refresh → retro → doors/claim gates → decoys → repair loop), the close-out decoy
   evaluation in `_run_with_pool`'s `finally`, and the split `_Tally` accounting.
3. `tooling/selfheal/scripts/process_retro_weekly.sh` + `tooling/selfheal/systemd/` — the
   absorbed retro + the timer units ф4 rewires to 03:00 Kyiv.
4. `tooling/selfheal/store.py` — the sanitize choke point + the CHECK-mirroring Literals; new
   writes go through here, never raw SQL in services.

## GOTCHAS (Post-work finds — the engine they describe is on master)
- **Wall-clock cancellation kills fixer trees now** (`claude_proc.py` catches
  `CancelledError` → `killpg`, commit `31aff298`). Without it an orphaned CLI session keeps
  running unattended — in production that is live paid spend. Any new subprocess the ф4 work
  adds must follow the same pattern (start_new_session + kill on every exit path).
- **Decoy evaluation runs in `_run_with_pool`'s finally** — on EVERY exit incl. timeout/crash.
  A corrupt/missing id file with `expected>0` warns (`decoy_id_file_missing_after_planting`);
  do not reorder it after `finish_run` (breaker state must land in the run row's meta).
- `coerce_float`/`coerce_int` (claude_proc.py) reject negatives and non-finite — REUSE them
  for any untrusted JSON field ф4 parses (miner, packages); never bare `float()`/`int()`.
- `EngineLimits.__post_init__` enforces `concurrent_fixers <= ceiling` structurally; test
  configs constructing custom limits must respect it.
- The shim (`tests/tooling/selfheal/engine/conftest.py`) knows modes
  ok|error|hang|garbage|crash, `CLAUDE_SHIM_HANG_S` picks the hang duration — keep durations
  distinct per test when pgrep-ing for orphans (3671 is taken by the claude_proc hang test).
- `demoted` is a first-class remainder counter (tally + `runs.meta.demoted` + RunSummary);
  planned = done + skipped + demoted + still-open. Reports must not fold it into `skipped`.
- Whole-directory mypy over `tests/tooling/selfheal/` trips on two PRE-EXISTING files
  (`test_sanitize_properties.py` hypothesis `characters()` categories tuple,
  `test_model_sql_sync.py` enum iteration) — outside ф3's diff, left unfixed; scope /lint to
  changed files or fix them in ф4 as a small task.
- The retro script's own log filename is `others/retro/$(date -u +%F).json` and the conductor
  reads `datetime.now(UTC).date()` — both UTC; keep them in lockstep if either side changes.
- Agent-tool worktrees IGNORE the `worktree.baseRef` pin (see the 2026-07-22
  process-observations row) — a dispatched worktree agent may sit on month-old `main`; tell
  it the expected HEAD sha.

## NOT DONE / residual (mandatory)
- **The repair loop has still never run against a real `claude`** — every end-to-end proof is
  on the stub shim (the ф3 T12 probe was the only live CLI spend). The ф4 trial is the first
  real run; doors stay closed until the owner opens them.
- Resume-by-session-id survivability — noted in the ф3 plan, deferred to ф4
  (`--session-id`/`-r` exist in the CLI).
- The pre-existing mypy debt in the two test files above (out of ф3 scope).
- The still-open repair `retro18-p9-brain-cyrillic-guard` waits on the owner (unchanged).
- Repair 59 (others/ sweep proposal) untouched — owner queue.
- Repair 62 (D22 budget wording vs subscription-wallet reality) — owner decision pending;
  restate at ф4 per the Execute hand-off's note.
- process-observations this session: **1 row appended** (Agent-tool worktrees ignore the
  baseRef pin — step-6 dispatch detour).

## Self-review (mandatory)
- MISS: my step-6 dispatch prompts did not tell the worktree agents their expected HEAD sha —
  both landed on month-old `main` and burned time self-correcting; the fix is one line in the
  dispatch prompt (now also a process-observations candidate).
- SIMPLER: the decoy-leak fix (neutral repair_class) took a grep over consumers to prove safe;
  asking "who READS this column during a run?" at Design would have caught the leak before it
  shipped — the same "what does each callee also expose?" habit the Execute self-review named.
- TWICE: ran the full suite three times (steps 0, 6-pre-commit, 7) where the middle run could
  have been the selfheal subsuite only; the canonical-command rule makes the full run the safe
  default, so this is noted, not changed.
- TIME leak: none material — the reviewer fan-out (6 agents) and their fix round were the
  session's bulk and each finding either shipped or carries a reasoned push-back.

## NEXT
Plan — invoke `dev-plan` → `docs/development/plans/2026-07-22-selfheal-f4-plan.md` (or the
day's date), from the design §H/§I/§J/§K + this file.

## OUT of scope
ф5 CLAUDE.md rewrite (and its half of the file-deaths repointing) · ф6–ф9 autonomous phases ·
prod brains, Telegram delivery (owner rejected), deploys · reopening the doors (owner-only) ·
editing `.claude/hooks/**`/`settings.json` (owner button) · the engine's frozen limits.
