# Hand-off — selfheal-ф4 (Saturday)

**Backlog row:** `docs/development/backlog.md` → «### selfheal» → "selfheal-ф4 — Saturday".
**Design:** `docs/development/plans/2026-07-20-selfopt-bootstrap-design.md` (READ FIRST — §H
Saturday works, §I file deaths, D20-9, D22, D23, D25, D26, D29; ONE design serves all nine
phases, no further designs).
**Plan:** `docs/development/plans/2026-07-22-selfheal-f4-plan.md` (the full contract — 13
tasks, Clarify log 1–17, external-API ledger, self-verify PASS).

## Checklist
- [x] Plan · commit `4253c1a9`
- [ ] Execute · commit `<hash>`
- [ ] Post-work · commit `<hash>`

## WHAT this phase is
Make Saturday WORK end to end: rot checker (age+TTL+symbol-drift, 14-day grace) · package
mechanism per D23 (incl. the Claude Code CLI row + `kind=memory` rows; `/checkup` as second
unused-signal) · `/mock-sync` via a Sonnet agent · transcript miner → `metrics` (self-recursion
filters per D20-9) · retro absorption INTO Python (outcome stamps, 30-days-clean auto-holding,
veto-pattern demotion — owner button until the rules door opens) · records archive for OPEN
repairs (30-day `cleanupPeriodDays` guard, D29) · DB dump · file-accumulators die + repointing
(zero-broken-links guard) · report = DB rows only · spec `docs/system/tooling/selfheal.md`
(§K — machine construction + "For the owner" section). Timer already at 03:00 Kyiv (ф3 T10) —
verify-only.

## LOCKED decisions (ф1–ф3 ones stand — never re-litigate)
- ONE design for all nine phases; the design doc lives until ф9's Post-work (D30).
- Limits are FROZEN (D22, `tooling/selfheal/engine/limits.py`); only the owner moves them.
  ф4 may append ENGINEERING defaults only (works budget caps $8/$3/$2 — plan Clarify 13).
- D26 model ladder: attempt-1 Sonnet (+`--advisor claude-opus-4-8` only for `meta.hard`),
  attempt-2 Fable, verifier always Sonnet, toolless, no advisor. Works models (ф4 plan):
  retro Opus, mock-sync/checkup Sonnet.
- The $10/run budget meters the REPAIR LOOP only; works spend is recorded ON TOP (split
  accounting, owner «делай» 2026-07-22, `07c9aa65`). ф4 swaps the retro-cost READ MECHANISM
  (json file → direct ClaudeOutcome) — the split model itself is unchanged (Clarify 4).
  Owner word 2026-07-22 (post-Plan chat): «оставить 10» — the $10 cap STAYS; the
  mechanism swap was explained and not vetoed. The 🟡 item is CLOSED — do not re-ask.
- Doors are CLOSED today; reopening is the OWNER's alone (D27.2). The package auto-apply
  lane is doors-gated too. The ф4 TRIAL is the first time a real fixer/verifier runs.
- Machine time is UTC end-to-end (D25); only the systemd trigger is 03:00 Europe/Kyiv.
- Decoy identity NEVER appears in the DB during a run (`31aff298`): neutral
  `repair_class`/`seed_key`; do not "clean up" the neutral naming.
- Report = DB rows only, NO Telegram (owner; `.env.test` has no RETRO_TG_CHAT_ID — probed).

## SCOPE of next step (Execute)
Implement the plan task-by-task with TDD, T1 → T13 (each task = own commit; [P] tasks may
reorder within their band). All signatures, prompts, SQL, repoint texts and exact test
expectations are IN the plan — do not re-derive.

## READ-FIRST
1. The plan `2026-07-22-selfheal-f4-plan.md` END TO END (incl. Clarify log + Norms) before
   any code.
2. Design §H/§I/§J/§K + D22/D23/D25/D26/D29 for the why behind each task.
3. `tooling/selfheal/engine/conductor.py` (`_run_workload` order, `_Tally`, close-out
   finally invariants) + `store.py` (choke point) + both test conftests (throwaway DB,
   claude shim modes; hang duration 3671 is TAKEN — pick distinct ones).

## GOTCHAS (carry-overs + Plan-time finds)
- **Wall-clock cancellation kills fixer trees** (`claude_proc.py` CancelledError → killpg,
  `31aff298`): any NEW subprocess ф4 adds (works legs, pg_dump) must not orphan paid CLI
  sessions — works go through `run_claude` (already safe); pg_dump/git are cheap and local.
- **Decoy evaluation runs in `_run_with_pool`'s finally on EVERY exit** — T9's close-out
  additions (archive, dump) go AFTER `finish_run`, never between decoy eval and it.
- `coerce_float`/`coerce_int` for EVERY untrusted JSON field (works results, plugin JSON) —
  never bare `float()`/`int()`.
- `EngineLimits.__post_init__` enforces `concurrent_fixers <= ceiling`; the limits
  drift-lock test pins owner numbers — extend its pin list for the three new engineering
  fields (T7).
- The shim dispatches VERIFIER on `--json-schema`; T4/T7 extend it (plugin subcommand,
  --version) — extend BEFORE the branches that consume it, keep argv-sentinel appends.
- `test_conductor.py` uses `skip_retro` at 4 sites (~70/~290/~327/~354) — renamed
  `skip_works` in T7, do them together or the suite goes red mid-task.
- Marketplace clone `claude-plugins-official` has NO git upstream (probed) — the drift
  check is fail-soft per clone (Clarify 9); never let it fail the run.
- The zero-broken-links guard (T10) will go RED on provenance docstrings if the two scrubs
  (miner.py ~line 3, seed_repairs.py ~line 7) are skipped.
- Owner-governed edits in T10 (dev-post-work, dev-hand-off, harden self-check,
  /process-retro, CLAUDE.md pointer) are authorized by design §I + the applied-sync
  exception (Clarify 1/2) — ONLY the enumerated lines; list the CLAUDE.md edit as
  applied-sync in this hand-off's owner block at Execute.
- T10 order is MIGRATE-THEN-DELETE: run `migrate_observations.py` against the live DB and
  record the inserted count BEFORE `git rm` of process-observations.md.
- Agent-tool worktrees IGNORE the `worktree.baseRef` pin — a dispatched worktree agent may
  sit on month-old `main`; tell it the expected HEAD sha (process-observations row
  2026-07-22, now a DB proposal after T10).

## NOT DONE / residual (mandatory)
- The repair loop has still never run against a real `claude` — unchanged; doors closed
  until the owner + trial.
- Hook fire-log accounting (D7) has NO substrate — journal as a proposal row at Execute
  (plan Owner report ⚪).
- Repair 62 (D22 budget wording vs subscription-wallet reality) — owner word still
  pending; restate in the Execute session-end report.
- The still-open repair `retro18-p9-brain-cyrillic-guard` waits on the owner (unchanged).
- Repair 59 (others/ sweep proposal) untouched — owner queue.
- Observations journaled this session: 0 (honest zero — Plan found no new process
  friction beyond what the plan itself absorbs).

## Self-review (mandatory)
- MISS: the first plan draft let the checkup leg write proposal rows on "corroboration"
  no task implemented — caught at self-verify, narrowed to metrics-only (Clarify 14).
  The habit that caught it: walking every Clarify claim back to a named task.
- SIMPLER: killing `process_retro_weekly.sh` outright (instead of repointing it) deleted
  a whole indirection layer — the retro-cost json read, its lockstep gotcha, and three
  conductor tests' scaffolding collapse into direct `ClaudeOutcome` accounting.
- TWICE: read the plugin inventory surface twice (list --json, then installed_plugins.json)
  before realizing both are needed (list = enabled state, file = gitCommitSha) — recorded
  in T4 so Execute reads them once each.
- TIME leak: none material; the longest stretch was the mandated skill reads (7 skills).

## NEXT
Execute — invoke `dev-execute` → implement `docs/development/plans/2026-07-22-selfheal-f4-plan.md`
task-by-task (T1 → T13), TDD, one commit per task.

## OUT of scope
ф5 CLAUDE.md rewrite (only the T10 applied-sync pointer swap) · ф6–ф9 · reopening doors
(owner-only) · editing `.claude/hooks/**`/`settings.json` (owner button) · prod brains ·
Telegram delivery · frozen owner limit values · mock_server code itself (the /mock-sync
AGENT owns that at runtime, not ф4).
