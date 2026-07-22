# Hand-off — selfheal-ф4 (Saturday)

**Backlog row:** `docs/development/backlog.md` → «### selfheal» → "selfheal-ф4 — Saturday".
**Design:** `docs/development/plans/2026-07-20-selfopt-bootstrap-design.md` (READ FIRST — §H
Saturday works, §I file deaths, D20-9, D22, D23, D25, D26, D29; ONE design serves all nine
phases, no further designs).
**Plan:** `docs/development/plans/2026-07-22-selfheal-f4-plan.md` (the full contract — 13
tasks, Clarify log 1–17, external-API ledger, self-verify PASS).

## Checklist
- [x] Plan · commit `4253c1a9`
- [x] Execute · commits `2d2ccc09..2ac07b10` (13)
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

## SCOPE of next step (Post-work)
Run the strict sequential quality gate over the phase's OWN commit range
`2d2ccc09..2ac07b10` (13 commits) — never `main..HEAD`. Steps 0–9 in order; step 6's
reviewer fan-out owns the bug hunt (Execute deliberately did not do it).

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
- The repair loop has still never run against a real `claude` — unchanged; doors stay
  closed until the owner + the trial. The ф4 live pass ran with `--skip-works`, so no
  paid session has exercised the fixer/verifier chain yet.
- Hook fire-log accounting (D7) has NO substrate — a hook edit is an owner button.
  Journaled as a proposal row (Owner report ⚪).
- Repair 62 (D22 budget wording vs subscription-wallet reality) — owner word still
  pending; restated in this session's owner report.
- The still-open repair `retro18-p9-brain-cyrillic-guard` waits on the owner (unchanged).
- Repair 59 (others/ sweep proposal) untouched — owner queue.
- The rot checker found ZERO findings on the live pass: every artifact was re-seeded this
  run, so all 144 sit inside the 14-day newborn grace, and 143 have no passport at all
  (passportization is ф6's whole job). The checker's real yield cannot be judged until
  ф6 — do not read the zero as "the estate is clean".
- Three pre-existing dirty files were deliberately NOT committed by this phase:
  `docs/development/conveyor-5-brain-case-bank.md`,
  `docs/development/plans/2026-07-10-dry-4-research-brief.md`, `tooling/dry/probe/kpi.json`.
  They predate Execute and belong to earlier discussion sessions — Post-work should
  commit or revert them, not inherit them silently.
- Observations journaled this session: 1 (repair 66 — the `git add -u` sweep).

## ⚠️ Owner — proposals
- **applied-sync: `CLAUDE.md`** («Propose improvements» block) — the two sentences that
  pointed at `docs/development/process-observations.md` now point at the journal CLI, and
  "Weekly `/process-retro` turns the accumulator…" became "The Saturday run turns journaled
  observations… (report = DB rows)". Authorized by the standing narrow applied-sync
  exception (retro P6) — the citation's target was deleted by THIS change. Nothing else in
  CLAUDE.md changed; the full block rewrite is still ф5.
- **applied-sync: `.claude/commands/process-retro.md`** — inputs, step 8 bookkeeping, the
  line-1 script pointer and the report lifecycle repointed to the DB; step 8b (skill
  scoreboard) deleted with its file. Authorized by design §I.
- **applied-sync: `dev-post-work` step 3 · `dev-hand-off` (count line + checklist item 5) ·
  `harden-skill/self-check.md` line 86 · `tooling/dry/probe/kpi.py`** — each had a pointer
  at a file this change deleted; only those lines moved. Authorized by design §I.
- 🟡 **Engineering defaults set without owner numbers** (say the word to change any):
  rot TTL 30/90/180 days · dump retention 8 · works caps retro $8 / mock-sync $3 /
  checkup $2 · retro model Opus · archive home `tooling/selfheal/backups/records/` ·
  no auto-resume (session ids are PERSISTED only).
- 🟡 **Retro-cost mechanism swap shipped** — the retro's spend now comes straight off the
  subprocess result instead of `others/retro/<date>.json`; `process_retro_weekly.sh` is
  deleted. The split model itself is unchanged ($10 still meters the repair loop alone).
  You did not veto this at Plan; it is now live.
- 🟡 **Repair 62** (D22 budget wording vs the subscription-wallet reality) still awaits
  your word — no code depends on it.

## Self-review (mandatory)
- MISS: `git add -u` on T7 swept three unrelated dirty docs into the commit; caught only
  by reading `git show --stat` afterwards, undone with `reset --soft` (`2fad888f`).
  Journaled as repair 66. Every later commit is path-scoped. The habit that caught it:
  reading the commit's own stat instead of trusting the add.
- MISS (smaller): T8's RED was not observed before writing the module — reconstructed
  post-hoc by moving the file aside. Recorded honestly in the ledger rather than papered
  over.
- SIMPLER: two conductor tests asserted "the shim was never invoked"; the package registry
  now legitimately calls the free `claude --version`. Rather than weakening them, the
  assertion became PRECISE — no `-p` (paid) session was launched — which is what they
  always meant.
- FOUND: the miner leg was scanning the REAL `~/.claude/projects` regardless of the
  injected config, so the conductor tests were mining live session data. Fixed by giving
  `default_project_dirs()` an override.
- TWICE: read `installed_plugins.json`'s shape twice (once at Plan, once here) — the plan's
  verbatim fixture made the second read cheap, which is exactly what it was for.
- TIME leak: none material. The longest stretch was T7 (conductor rewrite), which is
  inherent — it renames three fields across production and tests at once.

## NEXT
Post-work — invoke `dev-post-work` → the quality gate over `2d2ccc09..2ac07b10`.

## OUT of scope
ф5 CLAUDE.md rewrite (only the T10 applied-sync pointer swap) · ф6–ф9 · reopening doors
(owner-only) · editing `.claude/hooks/**`/`settings.json` (owner button) · prod brains ·
Telegram delivery · frozen owner limit values · mock_server code itself (the /mock-sync
AGENT owns that at runtime, not ф4).
