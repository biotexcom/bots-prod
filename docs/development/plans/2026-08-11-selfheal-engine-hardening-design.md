# selfheal-engine-hardening — design

Pre-phase 1 before selfheal-ф7 (owner word 2026-08-11). Sanitary package for the conductor,
born from the week's three environment deaths (run 71 root-check, run 73 argv limit, run 74
OOM) and the 2026-08-11 industry research (seed session 293d8b91; seed commit `a7fdaaae8`).
Backlog seed: `docs/development/backlog.md` §selfheal, row «selfheal-engine-hardening».

## 1. Problem

**Context.** The selfheal machine (spec `docs/system/tooling/selfheal.md`, engine
`tooling/selfheal/engine/`) now repairs autonomously on master (doors=open,
trial spent). One week of live operation exposed that the CONDUCTOR — not the
fixers — is the fragile part: environment deaths kill whole runs, burn the
queue's attempts, leave zombie state behind, and the owner's report channel
silently drops history. Ten hardening items were seeded by the owner 2026-08-11
after an audit (journal row 801) and an industry-research session.

**Evidence (all re-verified against the live DB and code in this Design session, 2026-08-11):**
- Run 71 (2026-08-08): all 12 fixers died at spawn (CLI root-check on
  `--dangerously-skip-permissions` without `IS_SANDBOX`; fixed for launches in
  `launchers.py` env, but the QUEUE burned: run meta `demoted: 12`, done 0).
  Attempts were hand-reset afterwards.
- Run 72 (2026-08-09): paid $6.73 for the works legs, then skipped the repair
  loop on the owner-claim interlock — money spent before the cheap gate ran.
- Run 73 (2026-08-09): home-lane fixer died at spawn on the Linux
  `MAX_ARG_STRLEN` argv limit (repair 764 — since fixed by
  `claude_proc._spill_oversized_args`); run failed at $62.75, demoted 6.
- Run 74 (2026-08-11): killed by the kernel — run meta `failed_by: "system OOM
  kill at 24.1G peak, 4 concurrent fixers, 30G box"`; row closed by hand.
- 32 `running` run-rows (runs 35–70, all 2026-08-06 manual drains) sit in the
  DB with no `finished_at` — nothing reaps them (seed said 15; live count is 32).
- 71 `fixed` repair rows carry no `meta.reported_at` — the report flag
  (`state.report_pending_run`) names only the LATEST run, and
  `SelfhealStore.mark_report_shown(run_id)` stamps only that run's rows, so
  every earlier run's outcome silently left the owner's channel.
- 28 `recurred` outcome stamps landed 2026-08-06..09 (27 `skill_content_stale`
  + 1 `wording`) — ≥3 in a trailing week — and NO code computes the breaker's
  second leg («≥3 reverted/recurred in 7 days»): only the decoy leg exists
  (`conductor.py` close-out → `evaluate_decoys`). Audit row 801. Most of those
  stamps are natural fact rot, not repair-quality failures — the letter of the
  rule is waived by the owner until the carve-out ships.
- Repair 550 failed twice and is meta-blocked: the prescription is IMPOSSIBLE.
  `.claude/rules/selfheal.md` already cites the correct
  `.claude/approved-config.sha256`; the checker's `_CITATION` regex
  (`checker.py:45`) has no boundary after the extension alternation, so it
  extracts the phantom citation `.claude/approved-config.sh` OUT OF `.sha256`
  (proven live this session: `_CITATION.findall` on the rule line returns
  `['.claude/approved-config.sh']`), and the row's `grep -qF` probe matches the
  substring forever.
- `_fixer_prompt` (`launchers.py`) builds from the repair row only: attempt 2
  receives the identical work order as attempt 1 (only the model escalates),
  blind to the stored `meta.verdict_reason` the verifier already wrote.
- `batch_by_nonoverlap` (`repair_queue.py`) packs barrier waves; each wave is a
  `TaskGroup` barrier (`conductor._run_repair_loop`), so one long task idles
  every other worker in its wave (live: a ~20-min hook task idled 3 workers).

**Decision drivers.** (a) A run must fail в first seconds, not after $7, when
the environment is dead; (b) an environment death must never be booked as a
fixer failure; (c) no machine state may outlive its process unreaped; (d) the
owner's channel must not lose history; (e) wall-clock per Saturday should drop
without touching the frozen limits; (f) the breaker's promise must be code, not
prose; (g) every mechanism stays deterministic Python — models only propose
diffs and verdicts (the machine's founding rule).

**Success criteria.** Each item lands with its own guard test; a simulated
spawn-death run consumes zero attempts and defers honestly; the janitor reaps
the 32 zombies on its first run; the catch-up report drains all 71 unreported
rows in one call; leg B computes 1 (not 28) on today's data and trips nothing;
row 550 is closed with the regex fixed; attempt-2 prompts carry the rejection
reason and never the failed diff.

**Out of scope.** See §7.

## 2. Decision

No single architecture fork — ten scoped mechanisms. Per-item option calls
(each had ≤3 options with one dominant criterion, so the weighted matrix is
skipped per dev-design §7; the reason per fork):

1. **Scheduling (item 6):** in-process ready-queue with per-path conflict set
   — over a Postgres `SKIP LOCKED` queue (one conductor process, queue ≤ 12
   rows; DB machinery adds round-trips and a second source of truth for zero
   concurrency gain) and over duration-sorted barrier waves (a straggler still
   pins its wave). The industry citations (Make -j / Bazel / Airflow ready
   queue, «The Tail at Scale») justify the MODEL, not a DB implementation.
2. **Deferral (items 1–2):** transient `systemd-run` timer to the next 03:00
   Europe/Kyiv, one retry per 48h window, timer-triggered runs only — over an
   in-process sleep (holds the run lock for hours, fights the 3h wall clock)
   and over skip-until-next-Saturday (a transient block costs a week; the seed
   explicitly says «defer to night»). Manual runs NEVER defer — they fail fast
   with the reason printed (the owner's drain sessions launch `--run-type
   manual` interactively and must keep working exactly as on 2026-08-06/11).
3. **Env-death detection (item 3):** outcome shape `ok=False AND tokens==0 AND
   error != "timeout"` — over an explicit per-path failure taxonomy (the shape
   covers run 71's exit-1, run 73's argv spawn death and run 74's SIGKILL by
   construction; a real failed attempt always burns tokens). A 45-min timeout
   stays a REAL attempt (work happened; conservative).
4. **Heartbeat (item 4):** `runs.heartbeat_at` + `runs.pid` columns + startup
   janitor under the run lock — over a lock-file mtime heartbeat (the run row
   is already the record; a column is queryable by the checker and the report,
   no second source of truth).
5. **Catch-up (item 5):** one atomic `mark_report_shown` stamping ALL
   unreported terminal rows — over per-run stamping in a loop (N transactions,
   and the flag-clear would detach from the last stamp; the G4 atomicity
   contract stays one transaction).
6. **Leg B placement (item 8):** deterministic counter in `retro.py`
   (the «facts only, no model» half), evaluated in the conductor's close-out
   `finally` beside `evaluate_decoys` — so reverts produced by THIS run
   (`settle_landed_hook`) count the same Saturday, and the breaker check runs
   on every exit path like the decoy leg.

**Reuse verdict:** extend the existing selfheal engine modules
(`conductor.py`, `repair_queue.py`, `launchers.py`, `claude_proc.py`,
`store.py`, `retro.py`, `checker.py`, `home_estate.py`) and compose the shared
components `libs.core.timezone` (`KYIV`/`now_kyiv` — the single clock module)
and `ClaudeBannerTemplates.classify_error`
(`libs/templates/claude_banners.py` — the existing rate-limit classifier every
Claude surface shares); build new (no catalog neighbour — the dry registry
covers `apps/` + `libs/` zones, `tooling/selfheal/**` is deliberately outside
the registry and the seeder never registers it; the reuse probe found 0
duplicate families in the area) ONLY for two new engine modules:
`engine/preflight.py` and `engine/janitor.py`.

## New components/concepts

Probe run (this session):
`uv run python -m tooling.dry.probe.reuse_probe "preflight smoke probe health check; heartbeat stale run reaper janitor cleanup; ready queue scheduler worker pool per-file lock; retry with verifier rejection feedback; circuit breaker trip counter; deferred run retry schedule; catch-up unreported report stamp" --area tooling/selfheal`

```
SOURCES: symbols ok · registry ok · live_code ok · features ok · glossary 4 rows
== similar symbols ==
  [registry] `libs.core.i18n` — Bilingual i18n helpers … (unrelated)
  [symbols] `Surface`, `AdPoolSourcesReader`, `ContactInProgramWriter.lock_contact_on_conn`,
  `ContactReturnToQueueWriter` … (bot components — none is a scheduling/preflight/janitor
  neighbour; the row-lock hits are asyncpg row locks for contact dedup, not a work queue)
  showing 7 of 516 raw matches
== similar FEATURES ==
  [features] `per-pool Claude concurrency (MED0 D1)` — the injected semaphore capping Claude
  CLI concurrency in the BOT (libs/llm/engine/pool.md) — a cap primitive, not a ready-queue
  scheduler; the conductor's parallelism stays its own TaskGroup workers.
  (other hits: error-reporting / logging docs — unrelated)
== duplicate families in your area ==
families in your area: 0 (repo total: 22)
```

New named concepts this design introduces: `engine/preflight.py` (launch-path
smoke probe + classification), `engine/janitor.py` (startup reaper for run
rows / worktrees / spill files), `run_ready_queue` (the pull scheduler inside
`conductor.py`), `breaker_leg_b_count` (`retro.py`), `is_env_death`
(`claude_proc.py`), `_rejection_block` (`launchers.py`).

## 3. Changes — overview

| № | What changes | Files |
|---|---|---|
| 1 | Preflight probe through the REAL fixer launch path + rate-limit classification | `engine/preflight.py` (new) · `engine/launchers.py` · `engine/claude_proc.py` |
| 2 | Cheap gates first: doors + owner-claim + preflight before the works legs; defer-to-night via transient systemd timer | `engine/conductor.py` · `engine/interlocks.py` · `.claude/rules/timezone.md` |
| 3 | Honest attempt accounting: env deaths consume no attempt, never demote; per-row cap 4; two consecutive env deaths abort the run (`limit_hit='env'`) | `engine/claude_proc.py` · `engine/conductor.py` · `engine/home_estate.py` · `store.py` |
| 4 | Heartbeat columns + startup janitor (reap dead `running` rows, stale fixer/trial worktrees, old spill files) | `db/migrations/007_engine_hardening.sql` (new) · `engine/janitor.py` (new) · `engine/conductor.py` · `store.py` |
| 5 | Catch-up report: stamp ALL unreported terminal rows in one transaction; revival clears the stamp | `store.py` · `.claude/rules/selfheal.md` §The report |
| 6 | Ready-queue scheduler replaces barrier waves; conflict set = declared path + grant roots; `batch_by_nonoverlap` deleted | `engine/conductor.py` · `engine/repair_queue.py` |
| 7 | Doctrine riders: reference-freshness policy + fact-probe preference (ruler paragraph + fixer-prompt line for the fact-rot classes) | `.claude/rules/selfheal.md` · `engine/launchers.py` |
| 8 | Breaker leg B mechanized: ≥3 quality failures in trailing 7d close the doors; fact-rot and drift recurrences carved out | `retro.py` · `engine/conductor.py` · `.claude/rules/selfheal.md` §Circuit breaker |
| 9 | Checker `_CITATION` regex boundary fix (phantom `.sh`-inside-`.sha256` citations); close row 550 + repair its corrupted meta; sweep other phantom rows | `checker.py` · data-op on the selfheal DB |
| 10 | Attempt 2 receives the verifier's rejection REASON (never the failed diff), both lanes, in-run and cross-run | `engine/launchers.py` · `engine/conductor.py` · `engine/repair_queue.py` · `engine/home_estate.py` |
| 11 | Migration 007 + closed-set updates (`deferred` run status, `env` limit_hit) and the enumerated readers of both | `db/migrations/007_engine_hardening.sql` · `store.py` · `engine/conductor.py` |
| 12 | Knowledge sync: spec + rule + timezone table updated to the shipped mechanics (incl. the spec's stale «doors are closed» line) | `docs/system/tooling/selfheal.md` · `.claude/rules/selfheal.md` · `.claude/rules/timezone.md` |

Owner reviewed this numbered list in chat 2026-08-11 («все ок закрывай дизайн»);
the optional 11th idea (an OOM pre-guard on fixer concurrency) was offered and
NOT taken into scope — recorded in §7.

## 4. Detail

### 4.1 Preflight probe (seed item 1)

New `tooling/selfheal/engine/preflight.py`:

- `build_preflight_launch(*, repo_root, limits) -> Launch` lives in
  `launchers.py` beside the other builders: the SAME flag skeleton as
  `build_fixer_launch` — `-p <probe prompt>`, `--output-format json`,
  `--dangerously-skip-permissions`, `--model FIXER_MODEL_ATTEMPT_1`,
  `--max-turns 1`, `--max-budget-usd 0.25`, env `IS_SANDBOX=1` — because the
  probe must die exactly where a fixer would die (run 71's death WAS this flag
  set on this env). cwd = `repo_root`; timeout 180 s. Prompt: a one-line
  health probe («Reply with exactly: OK»). No `SELFHEAL_REPAIR_ID` (it edits
  nothing).
- `run_preflight(config, claude_bin) -> PreflightVerdict` where
  `PreflightVerdict` is a frozen dataclass: `kind:
  Literal["ok","rate_limited","dead"]`, `detail: str`. Logic: run once; on
  failure wait 30 s and run once more (a network blip must not cost a week);
  on second failure classify `outcome.error + " " + outcome.result_text`
  through `ClaudeBannerTemplates.classify_error` — categories `rate_limit` and
  `credit_limit` → `rate_limited`, everything else → `dead`. Success requires
  `outcome.ok` only (the reply text is not asserted — the probe tests the
  LAUNCH PATH, not model obedience).
- `run_claude` change (`claude_proc.py`): the nonzero-exit branch currently
  returns `_failed(f"exit {n}")` and drops the text the classifier needs —
  it now returns `_failed(f"exit {n}: {stderr_tail} {stdout_tail}")` with each
  tail capped at 300 chars (same trim the log line already uses). Widens no
  signature; every existing reader treats `error` as opaque text.
- Cost/tokens of the probe are charged to the repair-loop tally
  (`tally.charge`) — the probe is the repair loop's gatekeeper; cents.
- Guard tests: probe launch argv contains the fixer's flag skeleton
  (drift-lock against `build_fixer_launch` diverging); classification table
  (rate-limit text → `rate_limited`, exit-1 root-check text → `dead`); retry
  fires exactly once.

### 4.2 Cheap gates first + defer-to-night (seed item 2)

`_run_workload` reorders to:

1. read `state.doors`;
2. **front gates, ONLY when doors == "open"** (a dormant run spawns no fixers,
   so probing the fixer path would be noise): (a) `owner_claim_state` —
   `foreign-live` → DEFER; (b) `run_preflight` — `dead` or `rate_limited` →
   DEFER. Both finish in the first seconds/minute, BEFORE the ~$7 works legs
   (run 72's lesson);
3. estate refresh + deterministic legs (unchanged);
4. works legs (unchanged);
5. retro stamps + expiry (unchanged);
6. repair loop — the owner-claim check REMAINS here too (both points, cheap
   subprocess): the front check exists to fail fast, the pre-loop check to
   keep the race window between gate and fixer launch as small as today.

**DEFER semantics.** The run row closes `status='deferred'` (migration 007)
with `finished_at=now()`, `planned=done=skipped=0`, `report_pending=True`, and
`meta.deferred_reason` = one of `owner_claim_live` / `preflight_dead` /
`preflight_rate_limited` plus the detail text. Then:

- `triggered_by == "timer"` only: schedule ONE retry —
  `systemd-run --on-calendar=<ISO> --unit=selfheal-retry-r<run_id> systemctl
  start selfheal-saturday.service`, where `<ISO>` = the next 03:00
  Europe/Kyiv at least 2 h in the future, computed via `now_kyiv()`/`KYIV`
  from `libs/core/timezone.py` (CRITICAL 4: no inline ZoneInfo).
  `.claude/rules/timezone.md`'s selfheal-trigger row gains the retry clause in
  the same change (its «keep in sync» law).
- Retry-loop cap WITHOUT querying systemd: a `state` key `retry_scheduled_at`
  (ISO UTC). A deferring run schedules only когда the key is absent or older
  than 48 h, then sets it; any run that reaches the repair loop deletes the
  key. A deferred run that finds a fresh key logs and reports «already
  retried — next Saturday is the backstop». `systemd-run` failure (nonzero)
  degrades to a warning + `meta.retry_schedule_failed=true` — the weekly timer
  is the backstop.
- `run_type == "manual"`: NEVER schedules; the CLI prints the deferral reason
  and exits (the operator is at the keyboard — the 2026-08-06/11 drain
  pattern is preserved; those sessions release the checkout claim first, as
  the seed session did, and then the claim gate reads clean).

Guard tests: gate order (a works launcher spy asserts zero works launches on
a deferring run); deferral row shape; retry-cap state-key logic (schedule /
skip-schedule / clear); manual-run no-schedule.

### 4.3 Honest attempt accounting (seed item 3)

- `claude_proc.py` gains `is_env_death(outcome: ClaudeOutcome) -> bool` :=
  `not outcome.ok and outcome.tokens == 0 and outcome.error != "timeout"` —
  the process died without doing ANY paid work (spawn death, root-check
  exit-1, argv death, OOM SIGKILL of the child, instant auth/API refusal).
  Timeout is excluded: a 45-min run did real work and stays a real attempt.
- Repo lane: `_attempt_repair` returns a frozen `AttemptOutcome(kind:
  Literal["done","failed","env_death"], verdict_reason: str | None)` instead
  of `bool` (the `verdict_reason` field also serves §4.10). Fixer env death →
  `merge_repair_meta` increments `meta.env_deaths` (+`last_env_death_run`),
  records NO attempt result, returns `env_death`. Verifier env death (checked
  on the verifier's outcome in `_verify_and_land` BEFORE `parse_verdict`
  treats the empty answer as an honest red) → same: no attempt consumed, the
  fixer's branch is discarded as today (rare; the re-do cost is accepted —
  simplicity over caching a worktree across runs).
- `_process_repair`: `env_death` breaks the attempt loop WITHOUT `_demote` —
  the row stays `open` untouched for the next run. Poisoned-row cap: when
  `meta.env_deaths` reaches 4, the row is parked `waiting` with
  `meta.env_death_cap=true` (named reason; the retro's PARKED digest section
  then surfaces it) — without the cap, a work order that reliably kills the
  CLI would eat a worker slot every Saturday forever.
- Run-level fuse: the tally counts CONSECUTIVE env deaths across repairs; 2 in
  a row = the environment died mid-run (e.g. the rate limit exhausted while
  running) → `tally.limit_hit = "env"` (migration 007 widens the CHECK), the
  scheduler drains remaining rows into `skipped`, `_final_status` maps
  `limit_hit == "env"` → `"failed"`. A successful REAL attempt (done or
  failed-with-verdict) resets the consecutive counter.
- Home lane (`home_estate.py`): the same tri-state via the same
  `is_env_death` helper and the same cap constants — run 71's home leg burned
  attempts identically, so both lanes change in lockstep (shared constants,
  one test parametrized over both lanes).

### 4.4 Heartbeat + startup janitor (seed item 4)

- Migration `007_engine_hardening.sql`: `ALTER TABLE runs ADD COLUMN
  heartbeat_at timestamptz, ADD COLUMN pid integer;` plus the two CHECK
  widenings (§4.11).
- `store.insert_run` gains `pid: int` and stamps `heartbeat_at = now()` on
  insert; `store.beat_run(run_id)` updates `heartbeat_at`. `_run_with_pool`
  spawns a 60-second heartbeat task right after `insert_run` and cancels it in
  the `finally` (supervised: `add_done_callback` logging, per the async
  norms).
- New `tooling/selfheal/engine/janitor.py`, called at the top of
  `_run_with_pool` (after migrations, before `insert_run`) — always under the
  run lock, so nothing it reaps can belong to a live conductor:
  1. `reap_stale_runs(pool, store)`: rows `status='running'` where (`pid` is
     NULL OR `os.kill(pid, 0)` raises `ProcessLookupError`) AND `started_at <
     now() - 10 min` → close `status='failed'`,
     `meta.failed_by='startup janitor: process dead, row reaped'`. PID
     liveness is the PRIMARY check (heartbeat staleness alone never reaps —
     a paused-but-alive process keeps its row); `PermissionError` counts as
     alive. The 32 legacy zombies (runs 35–70, pid NULL, 2026-08-06) are
     reaped by this exact rule on the first run.
  2. `sweep_stale_worktrees(repo_root)`: `git worktree list --porcelain` →
     every worktree whose basename matches `selfheal-(fixer|trial)-*` is
     removed (`--force`) + `git worktree prune`; branches `selfheal/fix-*`
     are deleted. TRIAL branches (`selfheal/trial-run-*`) are KEPT — a trial
     branch is the deliverable (`worktrees.remove_trial_worktree` precedent).
  3. `sweep_spill_files()`: unlink `/tmp/selfheal-work-orders/*` older than
     24 h (a run lives ≤ 3 h; `run_claude` already unlinks its own spills —
     this catches the OOM/SIGKILL leftovers).
  Each step guarded on its own (the `_close_out` convention): a janitor
  failure logs and never blocks the run.
- Guard tests: reap rule truth table (pid alive / dead / NULL × age);
  worktree sweep keeps trial branches; janitor failures don't propagate.

### 4.5 Catch-up report (seed item 5)

- `store.mark_report_shown(run_id)` re-scoped to the transactional-outbox
  read: ONE transaction that (a) stamps `meta.reported_at` on EVERY repair row
  with `meta->>'reported_at' IS NULL AND run_id IS NOT NULL AND status IN
  ('fixed','reverted','waiting','closed','decoy')` — all runs, not just the
  flagged one (`open`/`proposal` rows are still moving and are never
  stamped); (b) records the `report_shown` metric (value = rows stamped,
  `meta.run_id` = the flagged run, `meta.runs_covered` = the distinct run ids
  stamped); (c) deletes `state.report_pending_run`. The existing guard
  `test_store.py::test_mark_report_shown_stamps_and_clears_atomically`
  extends: it now also asserts rows of OLDER runs are stamped in the same
  transaction.
- `store.equip_repair`: reviving a `waiting` row (and promoting a `proposal`)
  also strips `meta.reported_at` — a revived row's NEXT outcome is news again;
  without the strip it would look pre-reported and vanish from the channel.
- Rule edit (`.claude/rules/selfheal.md` §The report, door contract at
  Execute): the report renders from ALL unreported rows (`reported_at IS
  NULL`), grouped by run — newest run first — then ONE `mark_report_shown`
  call. **CORRECTED at Plan by the OWNER's word (2026-08-11, «Б»):** the
  older runs are NOT a compact tail. Every row is rendered in full, one line
  each (id · artifact path · its one-line summary/reason); nothing is
  collapsed into a counter, however long the first catch-up runs. He was
  shown both shapes in chat and chose the full one. The
  `find_unreported_runs` 7-day backstop (`checker.py`) is unchanged.
- First execution after deploy drains the 71-row backlog in one report.

### 4.6 Ready-queue scheduler (seed item 6)

- `conductor._run_repair_loop` replaces the `batch_by_nonoverlap` +
  per-batch-`TaskGroup` shape with `run_ready_queue(context, ready)`:
  - Conflict key per repair, computed once: `frozenset({artifact_path} ∪
    grant_roots)` — grants join the conflict set (today's batching checks the
    declared path ONLY, so two repairs whose GRANTS overlap can already run
    concurrently; the rewrite closes that hole rather than copying it).
  - Shared state under one `asyncio.Condition`: `pending` (list, D22 order
    preserved), `in_flight` (set of leased paths). `limits.concurrent_fixers`
    worker tasks in one `TaskGroup`; each worker loops: take the FIRST pending
    repair none of whose paths `overlaps()` any in-flight path (the existing
    pure predicate, reused); if none is eligible but work is in flight —
    `cond.wait()`; if `pending` is empty or `tally.limit_hit` is set — drain
    remaining into `skipped` (once) and exit. On completion: release paths,
    `notify_all()`.
  - A freed worker pulls the next non-conflicting row IMMEDIATELY — the
    20-min hook task no longer idles the other three workers.
  - Unchanged invariants, pinned by tests: merge-one-at-a-time
    (`context.merge_lock` untouched), the budget check in `_process_repair`,
    worker-slot `worker_n` still names branches/`PG_TEST_NS` uniquely (one
    branch per slot at a time; `remove_fixer_worktree` deletes it between
    pulls, exactly as between batches today).
- **Deletion completeness — `batch_by_nonoverlap`:** reference sites
  enumerated repo-wide: `tooling/selfheal/engine/repair_queue.py` (definition
  — dies), `tooling/selfheal/engine/conductor.py` (import + call — replaced by
  `run_ready_queue`), `tests/tooling/selfheal/engine/test_repair_queue.py`
  (batching tests — replaced by scheduler tests: no-overlap property, D22
  order preference, straggler-does-not-block event-order test, limit-hit
  drain). `overlaps()` STAYS (reused by the scheduler). Plan re-greps before
  Execute (dev-plan §3 path-grep).

### 4.7 Doctrine riders (seed item 7)

- `.claude/rules/selfheal.md` (ruler) gains one compact block «Reference
  freshness · probe tiers»: (a) a VOLATILE external fact (version number,
  vendor URL, API default) inside an estate artifact is written as a POINTER
  to its live source or checked live at use time — never restated prose the
  machine re-fixes every TTL (all of this week's `skill_content_stale`
  recurrences were world-motion, not repair failures); a fixer repairing
  `skill_content_stale` / `rot_ttl_expired` prefers converting the claim to a
  pointer over refreshing the number; (b) probes prefer the `fact` tier
  (`cmd:`) wherever the target is mechanically checkable; `text:` is for
  substance no command can attest (the retro prompt already teaches this —
  the ruler states the doctrine once).
- `launchers.py`: `FRESHNESS_CLASSES = frozenset({"skill_content_stale",
  "rot_ttl_expired"})`; `_fixer_prompt` appends the freshness-policy line for
  those classes only.
- Guard: a grep-guard in `tests/test_selfheal_guards.py` pinning the ruler
  block's presence (the rules-gate promise-line convention), plus a prompt
  test for the class-conditional line.

### 4.8 Breaker leg B mechanized (seed item 8)

- `retro.py`:
  - `FRESHNESS_ROT_CLASSES = frozenset({"skill_content_stale",
    "rot_ttl_expired"})` — recurrences here are the world moving (the owner's
    2026-08-11 carve-out ruling: fact rot is not a repair-quality failure).
  - `RECURRENCE_UNRELIABLE_CLASSES = frozenset({"rot_symbol_drift"})` — the
    `_RECURRENCE` match is artifact+class-wide, so a NEW different citation in
    the same file stamps the OLD fix «recurred» (structurally false signal;
    additionally, a true same-citation recurrence can never re-queue at all —
    its seed key already exists — so the drift class's recurrence channel is
    unreliable in both directions). Drift QUALITY failures still count via
    REVERTS, which are always counted.
  - `async def breaker_leg_b(pool, *, now) -> tuple[int, tuple[int, ...]]`:
    count + ids of (rows `status='reverted'` with `updated_at > now-7d`;
    `status='decoy'` is excluded by construction — migration 005) plus (rows
    `outcome='recurred'` with `updated_at > now-7d` whose `repair_class` is in
    neither carve-out set).
  - `BREAKER_QUALITY_FAILURES_7D = 3` — mirrors the rule's number.
- `conductor._run_with_pool` close-out `finally`, after `evaluate_decoys`:
  compute leg B; record metric `breaker_leg_b_count` every run; when `count >=
  3` and the doors are open → `set_state("doors","closed", reason=f"breaker
  leg B: {count} quality failures in 7d (repairs {ids})", changed_by=f"run-
  {run_id}")`, `tally.breaker_tripped = True`. The reason NAMES the counted
  ids so the owner can audit a trip in one query; reopening stays his alone.
- First-deploy safety, verified on live data this session: trailing 7 days
  hold 0 reverted rows and exactly 1 countable recurrence (repair 294, class
  `wording`) — leg B computes 1, no wrongful trip.
- Rule edit (`.claude/rules/selfheal.md` §Circuit breaker, door contract): the
  leg-B sentence points at the mechanism and the carve-outs; the interim
  owner waiver text is replaced by the shipped rule. Guard test pins the
  threshold constant and both carve-out sets against the rule text (drift-lock
  both ways).

### 4.9 Checker regex fix + row 550 (seed item 9)

- `checker.py` `_CITATION`: append a boundary after the extension alternation
  — `(?![\w])` — so an extension match is never a proper prefix of a longer
  token (`.sh` inside `.sha256`, `.py` inside `.pyc`-style names). Trailing
  sentence punctuation (`.`, `,`, backtick) still passes (not `\w`).
  Regression test with the LIVE line from `.claude/rules/selfheal.md`
  (`…re-stamp `.claude/approved-config.sha256`…` → zero citations extracted)
  plus the positive cases (a real `.sh` citation still extracts).
- Data-op at Execute (through the store / psql, journaled):
  1. Close row 550: `status='closed'`, `close_label='obsolete'`,
     `close_reason` = «phantom citation: the checker regex extracted
     `.claude/approved-config.sh` out of the correct `.sha256` citation;
     regex fixed in <commit>; the rule file was never wrong».
  2. Repair row 550's corrupted `meta`: a hand `UPDATE … meta || '"…"'` turned
     the jsonb OBJECT into an ARRAY `[{…}, "json-string"]` (visible live);
     restore it to one object merging both halves (keep `blocked_on` as a
     proper key).
  3. Phantom sweep: re-run `cited_paths` with the fixed regex over every open/
     waiting `rot_symbol_drift` row's artifact; close any other row whose
     cited path evaporates under the fixed regex (same close reason shape).
- The checker will no longer re-seed the phantom (`checker-drift-…-e01a976c`
  seed key stays in the closed row, doubly safe).

### 4.10 Attempt 2 gets the rejection reason (seed item 10)

- `repair_queue.QueuedRepair` gains `verdict_reason: str | None`, read from
  `meta->>'verdict_reason'` in `_row_to_repair` — so a row demoted red in a
  PAST run carries its last refusal into the next run's attempt.
- In-run threading: `_attempt_repair` already returns `AttemptOutcome`
  (§4.3) whose `verdict_reason` carries the fresh refusal from
  `_verify_and_land`; `_process_repair` keeps `reason = fresh or stored` and
  passes it to `build_fixer_launch(…, rejection_reason=reason)`.
- `launchers.py`: `_FIXER_PROMPT` gains a `{rejection}` slot filled by
  `_rejection_block(reason)` — rendered ONLY when a reason exists: «A PREVIOUS
  ATTEMPT WAS REJECTED by the zero-context verifier. The rejection reason —
  fix exactly this, then re-check the whole prescription: <reason, capped at
  1500 chars>. You are deliberately NOT shown the failed diff — approach the
  task fresh; do not try to reconstruct the previous attempt.» The REASON
  only, never the diff: a model shown its own failed artifact reproduces the
  near-identical bug in 33–68 % of retries vs 2–14 % blind
  (arXiv:2607.26117), and a failed artifact in context lifts the per-step
  error rate ~7× (arXiv:2605.08563); reasoned critique is the half that
  helps (Reflexion arXiv:2303.11366; Self-Refine arXiv:2303.17651 — ~+20 %)
  — all four sources re-verified at arxiv.org in this session. Mechanically
  the diff CANNOT leak anyway: every attempt's worktree is created fresh from
  master and the failed branch is deleted in `_attempt_repair`'s `finally`.
- Home lane: the same `_rejection_block` through `build_home_fixer_launch`
  and the home attempt loop.
- Guard tests: attempt-2 prompt contains the stored reason (both lanes);
  attempt-1 prompt with no stored reason contains no rejection block; the
  block never renders the word-for-word probe/diff payload (shape test);
  cross-run path (row with `attempts=1` + stored `verdict_reason` → first
  in-run attempt is numbered 2 and carries the block).

### 4.11 Migration 007 + closed-set ripple (seed items 2/3/4)

`007_engine_hardening.sql`: the two `ALTER TABLE runs ADD COLUMN`s (§4.4) +
rebuild `runs.status` CHECK to include `'deferred'` + rebuild `runs.limit_hit`
CHECK to include `'env'` (drop constraint, re-add — the applied-migrations
runner applies it in a transaction; never edit an applied migration, database
rule 18).

Readers of the widened sets, enumerated (each updated or verified tolerant):
- `store.py`: `RunRowStatus` Literal += `"deferred"`; `LimitHit` +=
  `"env"`; `RunResult` unchanged shape.
- `conductor.py`: `RunStatus` Literal += `"deferred"`; `_final_status` maps
  `limit_hit == "env"` → `"failed"`; the deferral path writes
  `status="deferred"` directly.
- `.claude/hooks/session-start.sh`: numeric-only reads — tolerant, no change.
- `checker.py::find_unreported_runs`: status-agnostic (keys on
  `finished_at`) — a deferred run that somehow goes unreported for 7 days
  correctly re-escalates; no change.
- `tests/tooling/selfheal/**`: the Literal drift surfaces at mypy; the limits
  drift-lock is untouched (no frozen limit changes anywhere in this design).

### 4.12 Knowledge sync (process.md gate)

At Execute, in the same phase: `docs/system/tooling/selfheal.md` gains/updates
sections — the Saturday-run order (front gates + preflight), deferral +
retry, heartbeat/janitor, the ready-queue scheduler (replacing the batch
wording), leg B beside the decoy leg, catch-up report semantics — and its
stale opening «Today the doors are closed» paragraph is corrected to the live
state (doors=open since 2026-08-01, trial spent). `.claude/rules/selfheal.md`
edits (§4.5, §4.7, §4.8) ship through the door contract: harden marker, green
guard test cited by the promise line, own commit, journal row, zero-context
wording reader before the commit. `.claude/rules/timezone.md` row per §4.2.

## 5. Grill results (pre-mortem, design-grill mode — ≥5 failure causes + red-team)

1. **Poisoned row loops forever on env deaths** (item 3 removed the natural
   drain). → Mitigated in-design: `meta.env_deaths` cap = 4 → parks `waiting`
   with a named reason the retro digest surfaces (§4.3).
2. **Preflight false red defers a healthy Saturday; false green misses a
   fixer-only death.** → One in-probe retry after 30 s; deferral is loud
   (report + reason). False green is accepted honestly: the probe covers the
   LAUNCH-PATH classes that killed runs 71/73 (flags, env, auth, limits) —
   mid-run breakage is item 3's fuse (2 consecutive env deaths abort). The
   probe is necessary, not sufficient — stated in §4.1.
3. **Owner's manual drain pattern breaks** (front claim gate refuses the very
   runs that healed the queue on 2026-08-06/11). → Manual runs never defer nor
   skip works silently: they print the reason and exit; drain sessions release
   the claim first (proven pattern, seed session S5474). §4.2.
4. **Leg B wrongful self-lockdown on fact rot / drift false positives** (28
   recurred stamps this week would trip naive counting). → Carve-out sets as
   named constants + guard tests; live precondition verified: today's data
   computes 1. A wrongful trip fails SAFE anyway (doors closed = machine
   dormant; one owner word reopens). Blindness risk (carve-out too wide) is
   bounded: REVERTS always count, every class. §4.8.
5. **Scheduler rewrite drops an invariant** (merge-one-at-a-time, budget stop,
   lease exclusivity). → Each invariant named and pinned by its own test in
   §4.6; `overlaps()` and `merge_lock` are REUSED, not rewritten; the grant
   roots JOIN the conflict set, closing a pre-existing race the barrier
   version had.
6. **Deferral chain: retry defers again, schedules again, forever.** →
   `retry_scheduled_at` state key caps to one schedule per 48 h window; the
   weekly timer is the terminal backstop; `systemd-run` absence/failure
   degrades to a logged warning. §4.2.
7. **Janitor reaps a LIVE run** (suspended process, PID reuse). → PID
   liveness is the primary check, heartbeat is advisory; `PermissionError`
   counts alive; 10-min age margin; janitor runs under the run lock so no
   second conductor exists by construction. Residual PID-reuse window
   (recycled pid alive at check time) leaves the zombie for the NEXT start —
   accepted. §4.4.
8. **Catch-up stamp marks rows the report never rendered** (renderer and
   stamp drift apart). → One canonical set definition lives in the store
   method; the rule text instructs rendering exactly that set (grouped by
   run) — single query, cited by both. Residual: a session that stamps
   without rendering is the same honesty ceiling the report always had
   (`owner-report.md`); the 7-day checker backstop remains. §4.5.
9. **Rejection reason itself anchors attempt 2** (verifier pastes diff hunks
   into `reason`). → 1500-char cap + explicit «approach fresh» line; the
   worktree-from-master mechanics make artifact leakage impossible; residual
   text-level anchoring accepted (literature: abstract critique helps at this
   model scale). §4.10.
10. **Inversion check** — what would guarantee failure: shipping the scheduler
    without its event-order test (silent return to serial execution would
    LOOK green), or hand-editing migration 007 after apply (database.md 18),
    or forgetting the home lane in items 3/10 (run 71's home leg burned the
    same way — both lanes share the helpers by construction). All three have
    named guards in §4.
11. **Prerequisite feasibility** — no owner-side setup: `systemd-run` ships
    with the same systemd that already runs the Saturday timer; migration 007
    self-applies at conductor start; no new external service, no new secret.

## 6. Self-review

Passed this session (dev-design §10): sections cross-checked for
contradictions; signature-vs-prose pass done — the two widened signatures
(`AttemptOutcome` carrying `verdict_reason` consumed by §4.10's threading;
`ClaudeOutcome.error` carrying the classify-able text consumed by §4.1) are
declared in the same items that consume them; scope check: 12 changes, one
phase, no monolith split needed (items are independent, no cross-item
migration ordering except 007 before 2/3/4 — stated); duplication check: env
-death logic, rejection block and freshness classes each live in ONE module
shared by both lanes. Two seed claims corrected by evidence (32 zombies not
15; 28 recurred not 8; item 9's diagnosis replaced by the regex root cause) —
the seed's OWNER decisions themselves are unchanged.

## 7. Out of scope

- **The OOM cause itself** (24.1 G peak at 4 concurrent fixers on a 30 G box)
  — this phase only cleans up after deaths and aborts honestly. An
  OOM pre-guard (e.g. free-memory-aware fixer concurrency) was offered to the
  owner 2026-08-11 and not taken into scope; it stays a future item.
- **Hook-shadow verification** — pre-phase 2, its own design.
- **Full recurrence/seed-key semantics repair for the drift class** (same
  citation can never re-queue; different citation false-stamps `recurred`) —
  leg B is INSULATED from it (§4.8); the semantic repair itself is future
  work, journaled at Execute if it trips anything.
- **Frozen limits** — untouched everywhere (no new owner numbers; every new
  constant in this design is an engineering default under the D22 line).
- **The spec's broader refresh** beyond the sections §4.12 names.
