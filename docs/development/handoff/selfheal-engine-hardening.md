# Hand-off — selfheal-engine-hardening

**Backlog row:** `docs/development/backlog.md` → §selfheal → "selfheal-engine-hardening".
**Design:** `docs/development/plans/2026-08-11-selfheal-engine-hardening-design.md` (READ FIRST — the full spec).
**Plan:** `docs/development/plans/2026-08-11-selfheal-engine-hardening-plan.md` (the 16-task TDD list; three
signature AMENDMENTS were written into it at Execute — each marked `AMENDED at Execute`).

## Checklist
- [x] Design · commit `ee25a8030`
- [x] Plan · commit `23371372b`
- [x] Execute · commits `8f5ebd21f` … `ed5715af6` (16 commits, one per task + the two rule commits)
- [ ] Post-work · commit `<hash>`

## WHAT this phase is
PRE-PHASE 1 before selfheal-ф7: a 10-item sanitary package for the selfheal conductor,
hardening it against the environment deaths that killed runs 71/73/74. All ten shipped —
preflight probe, cheap-gates-first + defer-to-night, honest attempt accounting, heartbeat +
startup janitor, catch-up owner report, ready-queue scheduler, two doctrine riders, breaker
leg B mechanized, the checker phantom-citation regex fix, and rejection-reason feedback into
attempt 2.

## LOCKED decisions
Design + Plan stage (unchanged, all still current — see the previous hand-off revision in
`git show 4fbf61f9e` for their full text): attempt 2 gets the REASON never the diff · env
death := `ok=False AND tokens==0 AND error != "timeout"` · deferral = transient `systemd-run`
timer, timer-triggered runs only · scheduler = in-process ready queue · breaker leg B with the
two carve-out sets · item 9's diagnosis is the CHECKER REGEX · frozen limits untouched · the
OOM pre-guard stays out of scope (repair 803) · **the catch-up report is rendered IN FULL,
never collapsed into a counter** (owner's ruling «Б», 2026-08-11).

Execute stage (NEW — each is a SIGNATURE decision, no behaviour changed; all three are written
into the plan doc beside the interface they replace):
- **`build_preflight_launch` / `run_preflight` take no `limits`.** The probe's three numbers
  (1 turn · $0.25 · 180 s) are its own constants and no frozen limit binds it; a parameter
  kept "for later" is speculative (`CLAUDE.md`: no speculative abstraction).
- **`_front_gates(config, tally)` — no `store`.** The gates only read the checkout and the CLI;
  every DB write of a deferral happens in `_defer_run`, which does take the store.
- **The rejection reason rides on `repair.verdict_reason`, not a `rejection_reason=` parameter.**
  The planned parameter pushed `build_fixer_launch`, `build_home_fixer_launch` and the home
  lane's `_fix_in_worktree` to 9 arguments — one over the house PLR0913 cap of 8, which is
  fixed by extraction and never by `# noqa`. Callers pass `replace(repair, verdict_reason=…)`
  when this run produced a fresher refusal.
- **`env_deaths.py` exists** (not in the plan): T5's and T6's env-death bookkeeping were the
  same six lines, so they were extracted before T6's commit (dev-execute §2 twin check).
- **The test shim gained two knobs** — `CLAUDE_SHIM_PREFLIGHT` (the health probe answers on its
  own knob, so a failing FIXER mode is not a dead environment) and `CLAUDE_SHIM_COMMIT=perid`
  (each fixer commits its OWN marker file, so two repairs can land in one run). `crash` now
  also kills the AUDIT and VERIFIER launches — it models a process death, which no launch kind
  survives.

## SCOPE of next step
Post-work stage: the strict sequential quality gate over this phase's diff —
`git diff a29a8a99e..HEAD` (37 files: `tooling/selfheal/**`, `tests/tooling/selfheal/**`,
`tests/test_selfheal_guards.py`, `tests/test_rule_guards_drift.py`, `.claude/rules/selfheal.md`,
`.claude/rules/timezone.md`, `docs/system/tooling/selfheal.md`). Nothing under `apps/`, `libs/`
or `webapp/` was touched. Post-work also owns the reviewer fan-out that Execute deliberately
does not do (owner 2026-07-08), and the phase deletion + next-phase seed.

## READ-FIRST
1. This file's GOTCHAS, then `docs/development/ledger.md` — the Execute step ledger carries the
   re-measured live numbers, the twin-check verdict and the radar result.
2. `docs/system/tooling/selfheal.md` — it now describes the SHIPPED machine (front gates,
   deferral + retry, janitor, ready queue, both breaker legs, catch-up report). Any review
   claim about how the machine behaves should be checked against it first.
3. `tooling/selfheal/engine/conductor.py` — `_run_with_pool` (janitor → run row → heartbeat),
   `_run_workload` (front gates FIRST), `_process_repair` (the tri-state loop) and
   `_verify_and_land` (verifier env death before the red branch).
4. The four new modules, small and self-contained: `engine/preflight.py`, `engine/janitor.py`,
   `engine/scheduler.py`, `engine/env_deaths.py`.
5. `.claude/rules/selfheal.md` §Circuit breaker + §The report + «Reference freshness» — the
   three blocks the door contract shipped, with their four guards in
   `tests/test_selfheal_guards.py`.

## GOTCHAS
Carried and re-verified at Execute:
- `require-selfverify.sh` blocks a combined `git add && git commit` when a plan/design doc is
  staged — hit again this session at T4. Stage and commit in SEPARATE Bash calls.
- The claim gate runs TWICE by design (front gate + pre-loop) — do not "simplify" to one call.
- Trial BRANCHES are deliverables: the janitor removes trial WORKTREES and keeps the branches.
- Decoys stay exempt from the vacuous-probe pre-run and from every new pre-launch check.

Found at Execute (all new):
- **The front gate changes what a doors-open test means.** Any conductor test with the doors
  OPEN now runs the preflight through the shim. A test that wants a dead environment patches
  `conductor_mod.run_preflight` (or sets `CLAUDE_SHIM_PREFLIGHT=crash`); a test that wants a
  failing FIXER uses `CLAUDE_SHIM_MODE=error`. Conflating the two is what silently deferred 20
  existing tests mid-phase.
- **A foreign-live owner claim now DEFERS the whole run** instead of running the works and
  skipping only the repair loop. `test_owner_foreign_live_claim_skips_the_repair_loop` asserts
  the new truth; the run row carries `meta.deferred_reason='owner_claim_live'`.
- **`_final_status` takes the whole tally now** (it needs `deferred_reason`), not `limit_hit`.
- **jscpd's `minTokens: 100` cannot see a six-line twin.** The radar was 0 pairs all phase
  while a real twin existed — the `grep -rn "def <name>"` trigger is what caught it.
- **The `tests/` mypy ratchet was ALREADY red at phase start** (29 vs a ceiling of 27, measured
  on `a29a8a99e` in a scratch worktree). This phase fixed its own 3 errors plus 3 pre-existing
  ones and re-baselined the ceiling DOWN to 26. Journal row 806 records the detection gap.
- **`test_skill_size_drift.py::test_skill_and_command_files_within_house_cap` is RED and is not
  this phase's doing:** `.claude/skills/dev-plan/SKILL.md` is 284 lines against the 250 cap and
  was 284 before this phase; the machine's own repair 729 (`00251eed3`) pushed it over. Queued
  as launchable repair **809**. Post-work will meet this red — do not attribute it to the diff.
- **A rule file's line count is the cap, so prose can be re-wrapped to reclaim lines** — the
  ruler went 107 → 84 lines with identical content. Consequence: a guard asserting a rule
  PHRASE must normalise whitespace, or a re-wrap silently breaks it (that is why
  `test_the_report_rule_promises_the_catch_up_set_in_full` joins the text before asserting).
- **Passing a pre-dumped JSON string to a jsonb column through this pool writes a jsonb
  STRING** (the codec dumps it again) — that is exactly how the five malformed metas were born,
  and the first attempt of T12's repair reproduced it. Pass the dict.
- Free migration number: run `ls tooling/selfheal/db/migrations/` (007 was taken by this phase).
- Live counts age: re-derive them with the queries in the ledger's «Numbers re-measured» table,
  never from a copied number.

## NOT DONE / residual (mandatory)
- **The suite is not fully green:** 9841 passed, **1 failed** — the pre-existing `dev-plan`
  size-cap red described above (repair 809). Everything this phase wrote is green.
- **Nothing is deployed.** `master` only; the selfheal machine runs from the checkout, so the
  code is live for the NEXT run, but no `main` merge happened and none was asked for.
- **The janitor has not reaped anything yet.** The 32 zombie `running` rows are still there by
  design — the janitor runs at the start of a REAL conductor pass, never from the test suite.
  Verify after the first run: `psql -d selfheal -tAc "SELECT count(*) FROM runs WHERE
  status='running' AND finished_at IS NULL"` → expect 0.
- **The catch-up report has not been rendered.** The stamp set is 75 rows today (the plan's 77
  counted two rows that were already reported, hidden behind their malformed meta). The first
  attended session after the next run renders them — in full, per the owner's ruling.
- **The systemd retry has never fired end to end.** T4 pins it with a recorder-patched unit
  test and the argv form was proven live at Plan; a real deferral arming a real timer that
  really starts `selfheal-saturday.service` has still not happened. Stated as a known ceiling.
- **Leg B has never tripped** (it computes 1 against a threshold of 3 on today's data) — the
  trip path is covered by `test_three_quality_failures_close_the_doors`, not by a live event.
- **The preflight's false-green ceiling is unchanged**: it proves the LAUNCH PATH, not that a
  45-minute fixer session will survive. Mid-run death is item 3's fuse, by design.
- Observations journaled this session: **4** (805 the data-op · 806 the ratchet detection gap ·
  807 the rule edits · 809 the dev-plan cap breach, opened as launchable work).

## Self-review (mandatory)
- **MISSED at first pass:** I wired the front gates (T4) without predicting that the shim's
  failure modes would also kill the PROBE — 20 conductor tests went red at once and I diagnosed
  them one by one before seeing the single cause. Reading the shim's dispatch order BEFORE
  adding a new launch kind would have shown it in a minute: the shim branches on argv, and I
  added a launch whose argv no branch owned.
- **DID TWICE:** the env-death bookkeeping was written for the repo lane, then written again
  for the home lane before I extracted it. The plan even flagged both lanes as lockstep; the
  extraction should have been part of T5, not a T6 correction.
- **SIMPLER:** three separate signature amendments (T3, T4, T8) all had the same root — the
  plan sketched parameters that the house caps or plain YAGNI then rejected. A plan that
  writes signatures should count their arguments against PLR0913 while writing them.
- **TIME leak:** ~15 minutes proving the `tests/` mypy ratchet was already red (a scratch
  worktree + a full `mypy tests/` run) — unavoidable to make an honest claim, but it would
  have been free if any earlier stage ran the ratchets. That is what journal row 806 is for.

## NEXT
Post-work — invoke `dev-post-work` → the audit chain over `git diff a29a8a99e..HEAD`, then the
phase deletion + next-phase seed.

## OUT of scope
The OOM cause itself (repair 803) · hook-shadow (pre-phase 2, its own design) · the drift
recurrence/seed-key semantics repair (repair 802) · the `dev-plan` size-cap fix (repair 809 —
another artifact's repair, Tier 3) · any frozen-limit change · `settings.json` and hook WIRING ·
bot code (`apps/`, `libs/`, `webapp/`) · any deploy or `main` merge.
