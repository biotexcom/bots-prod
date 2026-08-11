# Hand-off — selfheal-engine-hardening

**Backlog row:** `docs/development/backlog.md` → §selfheal → "selfheal-engine-hardening".
**Design:** `docs/development/plans/2026-08-11-selfheal-engine-hardening-design.md` (READ FIRST — the full spec).
**Plan:** `docs/development/plans/2026-08-11-selfheal-engine-hardening-plan.md` (the 16-task TDD list — READ SECOND, it is the executor's script).

## Checklist
- [x] Design · commit `ee25a8030`
- [x] Plan · commit `23371372b`
- [ ] Execute · commit `<hash>`
- [ ] Post-work · commit `<hash>`

## WHAT this phase is
PRE-PHASE 1 before selfheal-ф7 (owner word 2026-08-11): a 10-item sanitary package for the
selfheal conductor, hardening it against the environment deaths that killed runs 71/73/74 —
preflight probe, cheap-gates-first + defer-to-night, honest attempt accounting, heartbeat +
startup janitor, catch-up owner report, ready-queue scheduler, two doctrine riders, breaker
leg B mechanized, the checker phantom-citation regex fix (repair 550's true root cause), and
rejection-reason feedback into attempt 2.

## LOCKED decisions
Design-stage (unchanged, all still current):
- Attempt 2 receives the verifier's rejection REASON only, NEVER the failed diff — owner-
  committed in the seed (`a7fdaaae8`); the four literature citations were re-verified at
  arxiv.org during Design (2607.26117 · 2605.08563 · 2303.11366 · 2303.17651).
- Env death := `ok=False AND tokens==0 AND error != "timeout"`; consumes NO attempt; per-row
  cap 4 → parks `waiting` with `meta.env_death_cap`; 2 CONSECUTIVE env deaths abort the run
  with `limit_hit='env'` (design §2 fork 3, §4.3).
- Deferral = transient `systemd-run` timer to the next 03:00 Europe/Kyiv, ONE retry per 48 h
  (state key `retry_scheduled_at`), TIMER-triggered runs only; MANUAL runs never schedule —
  they close `deferred` with the reason printed (protects the owner's drain-session pattern).
- Scheduler = in-process ready-queue (workers pull the next non-conflicting row), conflict set
  = declared path ∪ grant roots; `batch_by_nonoverlap` DELETED; `merge_lock` + budget check +
  D22 order preserved (§4.6).
- Breaker leg B: ≥3 quality failures in trailing 7 d close the doors; carve-outs =
  `FRESHNESS_ROT_CLASSES` {skill_content_stale, rot_ttl_expired} (owner's fact-rot ruling
  2026-08-11) + `RECURRENCE_UNRELIABLE_CLASSES` {rot_symbol_drift}; REVERTS always count.
- Item 9's diagnosis is the CHECKER REGEX, not the rule file — proven live again at Plan:
  `_CITATION.findall` over `.claude/rules/selfheal.md` returns
  `['.claude/approved-config.sh']` today and `[]` with the `(?![\w])` boundary, losing that
  phantom and nothing else.
- Frozen limits (D22) untouched everywhere; every new constant is an engineering default.
- OOM pre-guard NOT in scope (offered, owner did not take it) — journaled as repair 803.

Plan-stage (NEW — each carries its evidence; full reasoning in the plan's §3 Clarify log):
- **OWNER RULING 2026-08-11 («Б») — the catch-up report is rendered IN FULL.** He was shown
  both shapes in chat (compact tail vs every row) and chose every row: id · artifact path ·
  the row's one-line summary/reason, grouped by run, newest first, then the run-less group.
  Nothing is collapsed into a counter, however long the first catch-up runs (≈77 lines once,
  then normal weekly reports). This CORRECTS the design's §4.5 «compact catch-up tail»
  wording, which was edited in the same commit; the rule text T14 writes must say it in words
  and its guard asserts the phrase, so a later session cannot «tidy» a long report away.
- **C1 — the catch-up stamp set is wider than the design's.** It also covers `fixed` rows with
  `run_id IS NULL`. Evidence: `.claude/hooks/session-start.sh:14-15` counts
  `status='fixed' AND meta->>'reported_at' IS NULL` with NO run filter, so the design's
  narrower set would pin that line at a permanent, undrainable 33 (live: 71 unreported fixed
  rows, only 38 carry a run id). Unattributed `closed` rows stay OUT.
- **C3 — the test shim's `error` mode gains token usage** so it models a REAL failed session;
  `crash` (exit 3, zero tokens) is the env-death fixture. Without this, `is_env_death` would
  reclassify two existing tests' fixtures (`test_conductor.py:643`,
  `test_home_estate_fix.py:355`).
- **C4 — the ready-queue DRIVER lives in a new `engine/scheduler.py`** with callback seams
  (`process` / `conflict_key` / `should_stop` / `on_skipped`), not inside `conductor.py`:
  that file is 1086 lines, already 86 over the house 1000-line cap. Every §4.6 invariant is
  preserved; the pure `pick_next_ready` predicate sits beside `overlaps` in `repair_queue.py`.
- **C5 — the deferral helpers live in `engine/interlocks.py`** (`next_retry_at`,
  `may_schedule_retry`, `schedule_retry`, `RETRY_SCHEDULED_AT_KEY`) — the file the design's §3
  table already names for item 2.
- **C7 — `insert_run` gains `pid: int | None = None`** defaulting to `os.getpid()`: 13 call
  sites exist (12 in `tests/**`), and a required parameter would churn all of them.
- **C8 — the systemd calendar stamp is zone-qualified**: `f"{when:%Y-%m-%d %H:%M:%S} Europe/Kyiv"`.
  Proven live at Plan: the naive form resolved to 03:00 **UTC** (the system zone), the
  zone-qualified form to the intended Kyiv instant.

## SCOPE of next step
Execute stage: work the plan's T1 → T16 in order, one commit per task, TDD (failing test →
run → minimal implementation → run → commit). New files: `tooling/selfheal/engine/preflight.py`,
`engine/janitor.py`, `engine/scheduler.py`, `db/migrations/007_engine_hardening.sql`,
`tests/tooling/selfheal/engine/test_preflight.py` · `test_janitor.py` · `test_scheduler.py`.
Edited: `engine/conductor.py`, `engine/launchers.py`, `engine/claude_proc.py`,
`engine/repair_queue.py`, `engine/interlocks.py`, `engine/home_estate.py`, `store.py`,
`retro.py`, `checker.py`, `tests/tooling/selfheal/conftest.py` + the engine tests,
`tests/test_selfheal_guards.py`. Door-contract rule edits: `.claude/rules/selfheal.md`,
`.claude/rules/timezone.md`. Spec sync: `docs/system/tooling/selfheal.md`. One DB data-op
(T12). Nothing under `apps/`, `libs/`, `webapp/`.

## READ-FIRST
1. The plan `docs/development/plans/2026-08-11-selfheal-engine-hardening-plan.md` IN FULL —
   it names every file, interface, test, command and expected value; §3 (Clarify log) and §7
   (numbers to re-measure) are the two sections that must not be skimmed.
2. The design §4 in full — the plan implements it and never restates its reasoning.
3. `tests/tooling/selfheal/conftest.py` — the `selfheal_pool` throwaway DB and the
   `claude_shim` env knobs; every engine test rides these two, and T5 CHANGES the shim.
4. `tooling/selfheal/engine/conductor.py` — `_run_workload` / `_run_with_pool` /
   `_process_repair` / `_attempt_repair` / `_verify_and_land`: T4, T5, T7 and T10 all land here.
5. `.claude/rules/selfheal.md` §The report + §Circuit breaker — the two blocks T14 edits under
   the door contract.

## GOTCHAS
Carried from Design and re-verified at Plan:
- `require-selfverify.sh` blocks a combined `git add && git commit` for plan/design docs —
  stage and commit in SEPARATE Bash calls (hit live in both sessions).
- Migration discipline: the new file must REBUILD the two CHECKs (drop + add), never edit 001;
  the conductor self-applies migrations at start, so the schema ships with the code commit.
  Free migration number: run `ls tooling/selfheal/db/migrations/` (007 was free on 2026-08-11).
  The two constraint names are `runs_status_check` / `runs_limit_hit_check` — re-read them with
  `psql -d selfheal -c "\d runs"` before writing the DROPs; a wrong name aborts the migration
  transaction and the conductor dies at start.
- `mark_report_shown`'s guard `test_store.py::test_mark_report_shown_stamps_and_clears_atomically`
  is CITED by `.claude/rules/selfheal.md:86` — EXTEND it, keep the name.
- `works.py` and `home_estate.py` import conductor types under `TYPE_CHECKING` only — keep the
  one-way arrow when adding scheduler/tally fields; `engine/scheduler.py` must import NOTHING
  from the conductor (that is why it takes callbacks).
- The claim gate runs TWICE by design (front fail-fast + pre-loop correctness) — do not
  "simplify" to one call: the works legs take 30–60 min and the owner can claim mid-run.
- Decoys are exempt from the vacuous-probe pre-run — keep them exempt from any new pre-launch
  check too (their verifier exam must always run).
- Verifier env death is checked BEFORE `parse_verdict`'s empty answer becomes an honest red.
- Trial branches (`selfheal/trial-run-*`) are deliverables: the janitor removes trial
  WORKTREES but never those branches (`remove_trial_worktree` precedent).
- The 1500-char rejection cap + the «approach fresh» line are part of the LOCKED
  anti-anchoring decision, not styling.

Found at Plan (all new — none of these is in the design):
- **`_Tally.did_something` must count a deferral.** The design promises the deferred run row
  carries `report_pending=True`, but that flag is computed from planned+skipped+demoted+sweep —
  all zero on a deferred run. Without the fix (plan C6) the owner never learns why Saturday
  did nothing.
- **Five repair rows carry a malformed `meta`** (ids 550, 738, 764, 780, 801 — four jsonb
  ARRAY, one jsonb STRING, all from the seed session's bad `||`). `meta || jsonb_build_object(…)`
  APPENDS to an array instead of merging, and `meta->>'reported_at'` on an array is always
  NULL, so 738 and 764 would be re-stamped and corrupted at every report. Two belts, both in
  the plan: a `jsonb_typeof(meta) = 'object'` guard in the SQL and T12's repair of all five.
  Re-list before acting: `psql -d selfheal -c "SELECT id, jsonb_typeof(meta) FROM repairs WHERE jsonb_typeof(meta) <> 'object'"`.
- **`batch_by_nonoverlap` has FOUR consumers, not three** — the design's deletion list missed
  `tests/tooling/selfheal/engine/test_properties.py:120-133` (a hypothesis property). T7
  rewrites it over `pick_next_ready`; re-grep before that commit.
- **The phantom sweep closes THREE rows, not one** — 550 (`.claude/rules/selfheal.md`), 551
  (`.claude/hooks/config-change-watchman.sh`), 784 (`.claude/hooks/lib-config-sha.sh`); all
  three were probed with the fixed regex at Plan and lose the phantom and nothing else.
  **Consequence for pre-phase 2:** row 551 is listed as a hook-shadow PILOT in the backlog —
  it evaporates because it was never a real defect. Pilots 457, 332/436 and 719 remain.
- **Leg B's first-deploy precondition ages** — re-run BOTH queries at Execute (they are in the
  plan's T10 and §7) before wiring the trip. Measured 2026-08-11: 0 reverts + 1 countable
  recurrence → leg B computes 1, no trip. If the sum is ≥3 at Execute, STOP and tell the owner.
- **Ruff caps are the real constraint in `tooling/`, not the file-length ratchet.** The
  1000-line cap and the noqa ratchet scan `apps` + `libs` only
  (`tooling/dry/common/paths.py:6`), so `conductor.py` at 1086 lines is unpinned — but
  C901/PLR0912/PLR0915 still apply to changed files via `/lint`, and a `# noqa` is forbidden.
  The plan's T5 writes the `_record_red` extraction in ADVANCE because `_verify_and_land`
  would otherwise land at 11 of the 12 allowed branches.
- The started/completed pairing guard scans `apps`/`libs`/`scheduled_jobs.py` only
  (`tests/test_rule_guards_drift.py:199`) — the new engine events are outside it, so pairing
  them is a norm the reviewer enforces, not a test.

## NOT DONE / residual (mandatory)
- No code written, no tests written, no DB row touched — Plan produced the plan doc, the
  ledger, this hand-off and ONE journal row (repair 804).
- The `systemd-run` retry was smoke-tested at Plan (transient timer created, both timestamp
  forms compared, units stopped) but the FULL path — a deferred run arming a retry that
  actually starts `selfheal-saturday.service` at 03:00 Kyiv — has never run end to end. T4
  covers it with a recorder-patched unit test; the live end-to-end fires only on the first
  real deferral. Stated as a known ceiling, not a tick.
- The catch-up total (77 rows) is a Plan-time count, not a post-deploy measurement; the plan's
  §7 carries the queries to re-derive it at Execute.
- `docs/system/tooling/selfheal.md` line 12 still says «Today the **doors are closed**», false
  since 2026-08-01 — the correction is T15's, not done yet.
- Observations journaled this session: **1** (repair 804 — `dev-plan` §3 mandates reading all
  13 dry card shards even for a phase whose whole zone is outside the dry registry; the reuse
  probe already answers the same question in one line).

## Self-review (mandatory)
- **MISSED at first pass, caught on the fresh-eyes read:** I wrote T9's Definition-of-Done as
  a flat "77 rows stamped" before noticing that two of the five malformed-meta rows are
  `fixed` rows inside that very set — with the type guard they would NOT be stamped unless T12
  runs first. The DoD now states the dependency instead of a number that would have read as a
  failure at Execute.
- **TIME leak:** ~2000 lines of dry card shards read in full for a phase whose zone the dry
  registry deliberately excludes. Journaled as repair 804 rather than silently skipped —
  the rule is what needs the carve-out, not the reading discipline.
- **SIMPLER:** the deferral went through two homes (a private conductor helper, then a
  separate `engine/deferral.py`) before landing in `interlocks.py` — which the design's own §3
  file list had named from the start. Reading the design's table column instead of only its §4
  prose would have saved the detour.
- **DID TWICE:** the `batch_by_nonoverlap` consumers were enumerated once from the design and
  again by repo-wide grep; the second pass is what found the fourth site. Keeping the grep as
  the authority (never the design's list) is the habit worth carrying.

## NEXT
Execute — invoke `dev-execute` → work `docs/development/plans/2026-08-11-selfheal-engine-hardening-plan.md`
T1→T16, one commit per task.

## OUT of scope
The OOM cause itself (repair 803 holds the pre-guard idea) · hook-shadow (pre-phase 2, its own
design) · the full drift recurrence/seed-key semantics repair (repair 802) · any frozen-limit
change · `settings.json` and hook WIRING (forever the owner's) · bot code (`apps/`, `libs/`,
`webapp/` — the phase only READS `classify_error` and `libs/core/timezone.py`) · any spec
refresh beyond the sections the plan's T15 names.
