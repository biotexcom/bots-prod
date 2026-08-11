# selfheal-engine-hardening — PLAN

Zero-context TDD task list for the design
`docs/development/plans/2026-08-11-selfheal-engine-hardening-design.md` (READ IT FIRST, in
full — this plan implements §4.1–§4.12 and never restates their reasoning).

Phase: PRE-PHASE 1 before selfheal-ф7. Hand-off: `docs/development/handoff/selfheal-engine-hardening.md`.

---

## 1. Context briefing

### What this touches
The selfheal machine's CONDUCTOR — `tooling/selfheal/**`, a standalone async Python program
(no Dishka, no aiogram, no FastAPI) driven by systemd on Saturdays and by hand for drains.
It owns its OWN Postgres database (`selfheal`, DSN from `tooling/selfheal/db/pool.py`), its own
migration runner (`tooling/selfheal/db/migrate.py`) and its own write choke point
(`tooling/selfheal/store.py`). Bot code (`apps/**`, `libs/**`, `webapp/**`) is NOT touched —
the phase only READS `libs/templates/claude_banners.py::ClaudeBannerTemplates.classify_error`
and `libs/core/timezone.py` (`KYIV`, `now_kyiv`).

### Read FIRST (in this order)
1. The design doc §4 in full — every mechanism, signature and guard is specified there.
2. `.claude/rules/selfheal.md` — the ruler; §The report + §Circuit breaker are EDITED here.
3. `tooling/selfheal/engine/conductor.py` — `_run_workload` / `_run_with_pool` /
   `_run_repair_loop` / `_process_repair` / `_attempt_repair` / `_verify_and_land`.
4. `tooling/selfheal/store.py` — `mark_report_shown`, `equip_repair`, `insert_run`,
   `finish_run`, the Literal closed sets.
5. `tests/tooling/selfheal/conftest.py` — the throwaway-DB fixture (`selfheal_pool`) and the
   `claude_shim` stub binary with its env knobs. Every engine test rides these two.

### Global constraints (exact values)
- **Frozen limits are UNTOUCHED** (`tooling/selfheal/engine/limits.py`). Every constant this
  plan introduces is an engineering default, declared next to its use.
- Preflight: `--max-turns 1`, `--max-budget-usd 0.25`, timeout `180` s, ONE retry after `30` s.
- Env-death per-row cap: `4` (`meta.env_deaths`) → parks `waiting` with `meta.env_death_cap`.
- Run-level fuse: `2` CONSECUTIVE env deaths → `tally.limit_hit = "env"` → run status `failed`.
- Janitor: reap `running` rows older than `10` min with a dead/NULL pid; spill files older
  than `24` h; heartbeat interval `60` s.
- Breaker leg B: `BREAKER_QUALITY_FAILURES_7D = 3`, window `7` days.
- Rejection-reason cap: `1500` chars.
- Deferral: next `03:00 Europe/Kyiv` at least `2` h ahead; ONE schedule per `48` h window.
- Ruff: line-length 88, `C901` 10, `PLR0912` 12, `PLR0913` 8, `PLR0915` 50 — a breach is
  fixed by EXTRACTION, never `# noqa` (`tests/tooling/dry/test_size_ratchets.py`).
- Test command (canonical, `testing.md` §1): `uv run pytest tests/`.
- Mypy maintained surface is `apps libs main.py`; `tooling/` is not — but every file this
  phase writes is fully annotated and passes `uv run mypy tooling/selfheal/<file>` clean at
  the files it touches (`/lint` checks changed files).

### §2 skill audit trail (read / skip, with proof)
| Skill | Verdict |
|---|---|
| `python-idioms` | READ in full — every line of new code (guard clauses, `dict.get`, EAFP, f-strings, `frozenset` constants). |
| `error-handling-patterns` | READ in full — the env-death taxonomy, narrow excepts on the janitor/systemd paths, "log OR raise" for the store. |
| `structured-logging` | READ in full — every new path emits `*_started`/`*_completed` structlog events with the run_id contextvar already bound. |
| `python-testing-strategies` | READ in full — `asyncio_mode=auto` (no markers), `@pytest_asyncio.fixture`, mock at the boundary, no `sleep`. |
| `python-layered-architecture` | READ in full — new modules `engine/preflight.py`, `engine/janitor.py`, `engine/scheduler.py`; the one-way import arrow (conductor → module, `TYPE_CHECKING` back) is the `works.py`/`home_estate.py` precedent. |
| `python-design-patterns` | READ in full — the scheduler takes CALLBACKS (`process`, `conflict_key`, `should_stop`) instead of a class: "start with functions" + Strategy-as-function. |
| `async-python-patterns` | READ in full — `TaskGroup` for workers, `asyncio.Condition` for the ready queue, supervised heartbeat task with `add_done_callback`, `except*` awareness, never `wait_for`. |
| `postgres-patterns` | READ in full — `$1` params only, `timestamptz`, transaction context manager, CHECK rebuild in migration 007, jsonb codec already registered by both pools. |
| `test-quality` | READ in full — the scheduler's no-overlap invariant becomes a hypothesis property (it replaces the retired batching property). |
| `python-performance` | SKIPPED — no hot path and no data-structure choice on the critical path: the run's wall clock is dominated by Claude subprocesses (45-min fixer timeout), and the scheduler's queue is ≤12 rows. |
| `telegram-features` · `mock-telegram-server` | SKIPPED — zero Telegram surface: `grep -rn "aiogram\|bot\." tooling/selfheal/` returns no bot call; the machine reports through the chat, not the API. |
| `redis-patterns` | SKIPPED — the machine has no Redis; its state lives in the `state` table (`psql -d selfheal -c "SELECT key FROM state"`). |
| `fastapi-patterns` | SKIPPED — no routes; the conductor is a CLI/systemd process. |
| `docker-patterns` · `docker-networking-images` | SKIPPED — no compose/Dockerfile change; the run is a systemd oneshot on the host. |
| `dry` (cards + registry) | READ — see the catalog ledger in §4. |
| `harden-skill` templates | Used at T14/T15 (spec sync + rule edits) — the executor Reads `spec-template.md` in full there. |

### Out of scope (do NOT do these)
The OOM cause itself (repair 803) · hook-shadow (pre-phase 2) · the drift recurrence/seed-key
semantics repair (repair 802) · any frozen-limit change · `settings.json` and hook WIRING ·
bot code under `apps/**`, `libs/**`, `webapp/**` · any spec refresh beyond the sections §4.12
names.

---

## 2. Norms & Safeguards

- **Closed sets are types.** Every new string set is a `Literal` or a `frozenset` constant —
  never a bare `str` (`RunRowStatus`, `LimitHit`, `PreflightVerdict.kind`, `AttemptOutcome.kind`).
- **Frozen dataclasses** (`frozen=True, slots=True`) for every new value object.
- **Store-only writes.** No new module writes to the DB directly; every write goes through
  `SelfhealStore` (the sanitize choke point, D29-C2). Reads may query the pool directly
  (the `repair_queue.py` precedent).
- **Fail-closed.** An unreadable answer, a failed subprocess, a missing tool = the SAFE branch
  (defer / do-not-reap / count-as-alive). Never "assume green".
- **Never raise into the run.** Janitor, deferral scheduling and leg-B evaluation are each
  wrapped exactly like the existing `_close_out` steps: `try: … except Exception: logger.exception(...)`.
  The deliberate catch-all at those batch boundaries is the module's existing, documented
  convention — the traceback is logged, never swallowed.
- **Logging:** one `*_started` and one `*_completed` per new flow (`preflight_started`/
  `preflight_completed`, `janitor_started`/`janitor_completed`), plus named one-shot events
  (`run_deferred`, `repair_env_death`, `env_death_cap_reached`, `breaker_leg_b_counted`,
  `retry_scheduled`, `retry_schedule_failed`, `janitor_reaped_run`,
  `janitor_removed_worktree`, `janitor_removed_spill`). snake_case verbs, values as kwargs,
  never f-strings. DB free text NEVER enters a log line that the session-start hook reads
  (numbers/enums only — the ruler's injection rule).
- **Timezone:** all machine stamps stay UTC; the ONLY local clock is the retry schedule, which
  goes through `libs/core/timezone.py` (`now_kyiv`, `KYIV`) — inline `ZoneInfo` is forbidden
  (`.claude/rules/timezone.md` CRITICAL 4).
- **Migration discipline:** 007 is NEW; never edit an applied migration; CHECKs are rebuilt
  (DROP CONSTRAINT + ADD CONSTRAINT), never edited in place (`database.md` §18).
- **Commits:** one per task, message `feat(selfheal): <what>` / `fix(selfheal): <what>`;
  rule edits get their OWN commit (door contract). `git add` and `git commit` in SEPARATE
  Bash calls — `require-selfverify.sh` blocks a combined `add && commit` for docs.

---

## 3. Clarify log — every ambiguity found at Plan, and its resolution

| # | Question the design left open | Resolution (evidence) |
|---|---|---|
| C1 | §4.5 says the catch-up stamps rows with `run_id IS NOT NULL`, but the success criterion says "drains all 71 unreported rows". Live: 71 `fixed` rows are unreported, only 38 carry a run_id. | Stamp set = `reported_at IS NULL AND status IN ('fixed','reverted','waiting','closed','decoy') AND (run_id IS NOT NULL OR status='fixed')`. Reason: `.claude/hooks/session-start.sh:14-15` counts `status='fixed' AND meta->>'reported_at' IS NULL` with NO run filter — under the design's narrower set that line would read a permanent, undrainable `33` and nag forever (a FRICTION-class defect). The 277 unattributed `closed` rows stay OUT (retro rejections are not news). Report renders them as a final «earlier fixes (no run recorded)» group — see C14 for HOW MUCH of each row is rendered. |
| C2 | 5 repair rows carry a malformed `meta` (4 jsonb ARRAY, 1 jsonb STRING — ids 550, 738, 764, 780, 801; all from seed session 293d8b91's bad `\|\|`). `meta \|\| jsonb_build_object(...)` APPENDS to an array instead of merging, and `meta->>'reported_at'` on an array is always NULL → 738 and 764 (both `fixed`) would be re-stamped and corrupted at every report. | Two belts: (a) the stamp SQL carries `AND jsonb_typeof(meta) = 'object'`; (b) T13's data-op repairs ALL FIVE rows to a single merged object (the design named only 550). |
| C3 | §4.3's `is_env_death` := `not ok AND tokens == 0 AND error != "timeout"`. The test shim's `error` mode emits `is_error:true` with `"modelUsage":{}` → tokens 0 → it would classify as an ENV death and flip two existing tests that model a REAL failed session. | The shim's `error` mode gains a `modelUsage` block (same 10+5 tokens as the ok branch) so it models a session that DID work and then failed; `crash` mode (exit 3, no JSON, 0 tokens) is the env-death fixture. Affected tests re-checked one by one — see T5's BLAST list. |
| C4 | §4.6 puts `run_ready_queue` "inside conductor.py". `conductor.py` is already 1086 lines, over the house 1000-line cap (`dry` SKILL §2). | The DRIVER moves to a new `tooling/selfheal/engine/scheduler.py` and takes callbacks (`process`, `conflict_key`, `should_stop`); `conductor._run_repair_loop` calls it and SHRINKS. Every invariant §4.6 names is preserved and pinned; the pure `pick_next_ready` predicate lives beside `overlaps` in `repair_queue.py`, which is what makes the retired batching property test replaceable (C9). |
| C5 | §3's table lists `engine/interlocks.py` for item 2 but §4.2 does not say what lands there. | The deferral's two helpers: `next_retry_at(now)` (pure) and `schedule_retry(run_id, when)` (systemd-run), plus `RETRY_SCHEDULED_AT_KEY`. They are the "may the loop run / what happens when it may not" concern that module already owns, and it keeps conductor.py's growth to the reorder alone. |
| C6 | §4.2 says the deferral row carries `report_pending=True`, but `report_pending` is computed from `_Tally.did_something`, which counts planned+skipped+demoted+sweep — all ZERO on a deferred run. | `_Tally` gains `deferred_reason: str \| None`; `did_something` returns True when it is set. Without this the deferred run closes with the flag DOWN and the owner never hears why Saturday did nothing. |
| C7 | §4.4 says `insert_run` gains `pid: int`. `insert_run` has 13 call sites (12 in `tests/**`, 1 in `home_estate._audit_one`). | Signature becomes `insert_run(*, run_type, triggered_by, pid: int \| None = None)` and stores `pid if pid is not None else os.getpid()`. Zero call-site churn; a test-inserted row carries the live pytest pid, so the janitor never reaps it. |
| C8 | §4.2 says `--on-calendar=<ISO>` without pinning the string form. | Proven live at Plan (2026-08-11): `systemd-run --on-calendar="2026-08-12 03:00:00"` resolved to **03:00 UTC** (the system zone), while `--on-calendar="2026-08-12 03:00:00 Europe/Kyiv"` resolved to 00:00 UTC = the intended Kyiv hour. The pinned form is `f"{when:%Y-%m-%d %H:%M:%S} Europe/Kyiv"`. A naive string would silently schedule the retry 3 hours late. |
| C9 | §4.6's deletion-completeness list names 3 sites for `batch_by_nonoverlap`. | Re-grepped repo-wide at Plan: there is a FOURTH — `tests/tooling/selfheal/engine/test_properties.py:120-133` (a hypothesis property). It is replaced by the same property over `pick_next_ready` in T7. |
| C10 | Migration number. | `ls tooling/selfheal/db/migrations/` → 001–006 exist; **007 is free** (verified 2026-08-11). |
| C11 | §4.9's phantom sweep scope. | Live: exactly three open/waiting `rot_symbol_drift` rows cite the phantom — 550 (`.claude/rules/selfheal.md`), 551 (`.claude/hooks/config-change-watchman.sh`), 784 (`.claude/hooks/lib-config-sha.sh`). Probed with the FIXED regex against each artifact's text: the phantom disappears in all three and NOTHING else is lost. All three close `obsolete`. **Consequence to report:** 551 is listed as a pre-phase-2 (hook-shadow) PILOT — that pilot evaporates because it was never a real defect; 457, 332/436, 719 remain. |
| C12 | Where the verifier's env-death check goes. | In `_verify_and_land`, on the outcome returned by `_ask_verifier`, BEFORE `parse_verdict`'s empty-answer red is acted on (`_ask_verifier` already passes `""` to `parse_verdict` when `not outcome.ok`, so the honest-red path is reached today). |
| C13 | Does preflight run on a doors-closed or `--skip-works` run? | Doors-closed: NO (a dormant run spawns no fixers — design §4.2 step 2). `--skip-works`: YES — preflight gates the REPAIR loop, not the works. |
| C14 | **OWNER RULING 2026-08-11 — «Б»: no compact tail.** The design (§4.5) and this plan's first draft rendered older runs as a compact «catch-up» tail (counts per run). The owner was shown both shapes in chat and chose the FULL one. | EVERY unreported row is rendered IN FULL — one line each, carrying its repair id, its artifact path and its one-line `result_summary` (or `close_reason` / `revert_reason`), grouped by run, newest run first, then the «earlier fixes (no run recorded)» group. Nothing is collapsed into a counter, however long the first catch-up runs (≈77 lines once, then a normal weekly report). This overrides the design's «compact tail» wording, which is corrected in the design doc in the same commit. |

Nothing is left open.

---

## 4. External-API ledger + catalog check

**Catalog checked (dry skill):** cards read IN FULL — `cards-doctor.md`, `cards-lab.md`,
`cards-potential.md`, `cards-libs.md`, `cards-libs-llm.md`, `cards-libs-models.md`,
`cards-libs-repositories.md`, `cards-libs-flows.md`, `cards-libs-flows-confirm.md`,
`cards-libs-vision.md`, `cards-libs-telegram.md`, `cards-libs-telegram-rooms.md`,
`cards-libs-rooms.md`, plus `SKILL.md` and `docs/system/dry-registry.md`.
Symbol shards: NOT grepped — the registry's zone is `apps/` + `libs/` only (no `tooling.*`
row exists in `docs/system/dry-registry.md`), and this phase adds no symbol there.
Nearest neighbours considered: `libs.llm.engine.claude_pool` (a concurrency CAP, not a
ready-queue scheduler — a semaphore cannot express a per-path conflict set),
`libs.flows.topic_turns` (a Redis per-topic line queue for BOT surfaces — different substrate,
different unit, and `libs/` may not be imported into an estate-repair tool for a 1-consumer
mechanism). **Reused rather than rebuilt:** `overlaps()` (`repair_queue.py`),
`context.merge_lock`, `remove_fixer_worktree`, `remove_trial_worktree` (`worktrees.py`),
`ClaudeBannerTemplates.classify_error`, `libs.core.timezone.now_kyiv`/`KYIV`.
Reuse probe: the design's run (design §New components/concepts) covers every concept this
plan introduces — `preflight`, `janitor`, `ready queue scheduler`, `retry with verifier
rejection feedback`, `circuit breaker trip counter`, `deferred run retry schedule`, `catch-up
unreported report stamp` — with `families in your area: 0`. No re-run needed; the plan
introduces no concept outside that query (`scheduler.py` is the same "ready queue scheduler"
concept, only a different file).

**External surfaces the plan's own code touches** (each proven at Plan, not recalled):

| Dep | Surface used | Proof |
|---|---|---|
| `systemd-run` (systemd 259) | `--on-calendar=<stamp>`, `--unit=<name>`, bare command resolution, transient timer + service pair | Ran live 2026-08-11: `systemd-run --on-active=90 --unit=selfheal-probe-plan /bin/true` → "Running timer as unit: selfheal-probe-plan.timer"; `systemctl list-timers` showed it; `--on-calendar="… Europe/Kyiv"` resolved to the right UTC instant while the naive form did not (C8); a bare `systemctl` argument resolved to `/usr/bin/systemctl` (`systemctl show -p ExecStart`). All probe units stopped; `systemctl list-timers 'selfheal-probe*'` → 0. |
| `selfheal-saturday.service` | the unit the retry starts | `systemctl cat selfheal-saturday.service` → `ExecStart=/root/.local/bin/uv run python -m tooling.selfheal.engine.conductor --run-type saturday`, `Type=oneshot`, installed + `selfheal-saturday.timer` enabled (`OnCalendar=Sat *-*-* 03:00:00 Europe/Kyiv`). |
| `os.kill(pid, 0)` | liveness probe: `ProcessLookupError` = dead, `PermissionError` = alive-but-foreign | POSIX signal-0 semantics; the janitor treats `PermissionError` as ALIVE (fail-closed), per design §4.4. |
| `ClaudeBannerTemplates.classify_error` | `classify_error(text) -> ClassifiedError(category=…)`; category order is auth → credit_limit → server_overloaded → timeout → rate_limit → unknown | Read at `libs/templates/claude_banners.py:97-115` today. Consequence pinned in T3: only `rate_limit` and `credit_limit` map to `rate_limited`; an `auth`-shaped death maps to `dead` (correct — a dead credential is a dead environment). |
| `libs.core.timezone` | `KYIV`, `now_kyiv()` | Read at `libs/core/timezone.py:12-18`. |
| `asyncpg` | `pool.acquire()` + `conn.transaction()`, `$1` params, jsonb codec | Existing store patterns (`store.py:437`, `store.py:577`); both pools register the jsonb codec (`db/pool.py`, `tests/tooling/selfheal/conftest.py:29`). |
| `git worktree list --porcelain` | janitor's worktree enumeration | Standard porcelain: `worktree <abs path>` lines; the janitor matches basenames `selfheal-fixer-*` / `selfheal-trial-*` written by `worktrees.py:93,365`. |

Deferred verification: NONE.

---

## 5. Task graph

```
T1 migration 007 + closed sets
 ├─ T2 heartbeat + janitor
 ├─ T3 preflight probe            [P with T2]
 │   └─ T4 cheap gates first + defer-to-night
 ├─ T5 env-death tri-state (repo lane)
 │   ├─ T6 env-death tri-state (home lane)
 │   └─ T8 rejection reason → attempt 2 (needs T5's AttemptOutcome)
 ├─ T7 ready-queue scheduler      [P with T5/T6 — different functions]
 ├─ T9 catch-up report stamp      [P]
 ├─ T10 breaker leg B             [P]
 └─ T11 checker regex fix
      └─ T12 phantom sweep + malformed-meta data-op (needs T11's regex)
T13 doctrine riders — code half   [after T8: same file]
T14 rule edits (door contract, own commits)   [after T9/T10/T13 — cites their guards]
T15 knowledge sync — docs/system/tooling/selfheal.md
T16 full-suite verification + hand-off
```

`[P]` = independent; everything else is ordered by the dependency shown.

---

## T1 — Migration 007 + the widened closed sets

**Files:** `tooling/selfheal/db/migrations/007_engine_hardening.sql` (NEW) ·
`tooling/selfheal/store.py` · `tooling/selfheal/engine/conductor.py` ·
`tests/tooling/selfheal/test_migrate.py` (extend).

**Interfaces produced:** `runs.heartbeat_at timestamptz`, `runs.pid integer`;
`RunRowStatus = Literal["completed","failed","timeout","budget_stop","deferred"]`;
`LimitHit = Literal["time","budget","attempts","env"]`;
`conductor.RunStatus` += `"deferred"`.

**TDD steps**
1. Write the failing test in `tests/tooling/selfheal/test_migrate.py`:
```python
async def test_migration_007_adds_heartbeat_columns_and_widens_the_checks(
    selfheal_pool: asyncpg.Pool,
) -> None:
    await run_selfheal_migrations(selfheal_pool)
    cols = {
        r["column_name"]
        for r in await selfheal_pool.fetch(
            "SELECT column_name FROM information_schema.columns "
            "WHERE table_name = 'runs'"
        )
    }
    assert {"heartbeat_at", "pid"} <= cols
    run_id = await selfheal_pool.fetchval(
        "INSERT INTO runs (run_type, triggered_by, status) "
        "VALUES ('manual', 'test', 'deferred') RETURNING id"
    )
    await selfheal_pool.execute(
        "UPDATE runs SET limit_hit = 'env' WHERE id = $1", run_id
    )
    assert run_id is not None
```
2. Run: `uv run pytest tests/tooling/selfheal/test_migrate.py -q` → **FAIL**
   (`column "heartbeat_at" does not exist` / CheckViolationError on `'deferred'`).
3. Write `007_engine_hardening.sql`:
```sql
-- selfheal-engine-hardening §4.4/§4.11: the heartbeat pair the startup janitor
-- reaps by, plus the two widened closed sets (a DEFERRED run and an
-- environment-death fuse). CHECKs are REBUILT, never edited (database.md §18).
ALTER TABLE runs ADD COLUMN heartbeat_at timestamptz;
ALTER TABLE runs ADD COLUMN pid integer;

ALTER TABLE runs DROP CONSTRAINT runs_status_check;
ALTER TABLE runs ADD CONSTRAINT runs_status_check CHECK (status IN
    ('running', 'completed', 'failed', 'timeout', 'budget_stop', 'deferred'));

ALTER TABLE runs DROP CONSTRAINT runs_limit_hit_check;
ALTER TABLE runs ADD CONSTRAINT runs_limit_hit_check CHECK (limit_hit IN
    ('time', 'budget', 'attempts', 'env'));
```
   Both constraint names are VERIFIED against the live DB at Plan (2026-08-11,
   `psql -d selfheal -c "\d runs"` → `runs_status_check`, `runs_limit_hit_check` — Postgres
   generated them from 001's inline CHECKs). Re-run that one command before writing the file
   anyway: a wrong name aborts the migration transaction and the conductor dies at start.
4. Widen the Literals: `store.py:89-90` and `conductor.py:126-128` (keep the existing comment
   about `skipped_lock_held` never reaching the DB).
5. Run: `uv run pytest tests/tooling/selfheal/test_migrate.py tests/tooling/selfheal/test_model_sql_sync.py -q`
   → **PASS**. `test_model_sql_sync.py` needs NO change: its parametrize list covers
   `artifacts` (world/kind/rot_speed/importance) and `repairs`
   (found_by/provenance/status/close_label) only — the `runs` table is absent, so widening its
   two CHECKs cannot red it (read at Plan, `test_model_sql_sync.py:52-64`).
6. Commit: `git add tooling/selfheal/db/migrations/007_engine_hardening.sql tooling/selfheal/store.py tooling/selfheal/engine/conductor.py tests/tooling/selfheal/test_migrate.py` then
   `git commit -m "feat(selfheal): migration 007 — heartbeat columns + deferred/env closed sets"`.

**Definition of done:** on a fresh DB the `runs` table has both columns; a row with
`status='deferred'` and `limit_hit='env'` inserts; mypy sees the widened Literals.

**Risk / rollback:** a wrong constraint name aborts migration 007 → the conductor cannot
start. Rollback = delete the file (it is unapplied everywhere but the dev DB) and re-derive
the names from `\d runs`. On the LIVE DB the migration self-applies at the next conductor
start; it is additive and backwards-readable (old code ignores both columns).

---

## T2 — Heartbeat + startup janitor

**Files:** `tooling/selfheal/engine/janitor.py` (NEW) · `tooling/selfheal/store.py` ·
`tooling/selfheal/engine/conductor.py` · `tests/tooling/selfheal/engine/test_janitor.py` (NEW).

**Interfaces**
```python
# store.py
async def insert_run(
    self, *, run_type: str, triggered_by: str, pid: int | None = None
) -> int: ...          # stamps pid = pid or os.getpid(), heartbeat_at = now()
async def beat_run(self, run_id: int) -> None: ...   # UPDATE runs SET heartbeat_at = now()

# engine/janitor.py
STALE_RUN_MINUTES = 10
SPILL_MAX_AGE_H = 24

def pid_is_alive(pid: int | None) -> bool: ...        # None -> False; PermissionError -> True
async def reap_stale_runs(pool: asyncpg.Pool, store: SelfhealStore) -> int: ...
def sweep_stale_worktrees(repo_root: Path) -> tuple[str, ...]: ...
def sweep_spill_files(now: datetime, spill_dir: Path = _SPILL_DIR) -> int: ...
async def run_janitor(pool: asyncpg.Pool, store: SelfhealStore, *, repo_root: Path) -> None: ...
```
`run_janitor` guards each of the three steps on its own (`except Exception: logger.exception`),
logs `janitor_started` / `janitor_completed` (with `reaped`, `worktrees`, `spills` counts) and
NEVER raises.

**TDD steps**
1. Failing tests in `tests/tooling/selfheal/engine/test_janitor.py`:
   - `test_pid_liveness_truth_table` — parametrized: `None` → False; `os.getpid()` → True;
     a definitely-dead pid (spawn `subprocess.run(["true"])` and reuse its pid via
     `subprocess.Popen(["true"]); p.wait(); p.pid`) → False.
   - `test_reap_closes_only_dead_and_old_running_rows` — insert four `running` rows via SQL:
     (a) pid NULL + `started_at = now() - interval '2 hours'`, (b) pid NULL + fresh,
     (c) pid = `os.getpid()` + old, (d) pid = dead pid + old. Assert only (a) and (d) close
     `failed` with `meta.failed_by` naming the janitor; (b) and (c) stay `running`.
   - `test_worktree_sweep_removes_fixer_trees_and_keeps_trial_branches` — in a git sandbox
     (`_git(...)` helper copied from `test_conductor.py`), create one worktree per
     `create_fixer_worktree` and one per `create_trial_worktree`, then assert after the sweep:
     `git worktree list` holds neither, `git branch --list 'selfheal/fix-*'` is empty, and
     `git branch --list 'selfheal/trial-*'` still names the trial branch.
   - `test_spill_sweep_unlinks_only_old_files` — two files in a tmp spill dir, one with
     `os.utime` set 30 h back; assert only that one is gone.
   - `test_a_janitor_step_failure_never_propagates` — monkeypatch `reap_stale_runs` to raise;
     assert `run_janitor` returns and the log carries the exception event.
2. Run: `uv run pytest tests/tooling/selfheal/engine/test_janitor.py -q` → **FAIL**
   (ModuleNotFoundError — new module, trivially red, exempt from the red-probe rule).
3. Implement `janitor.py`, `store.insert_run(pid=…)` + `store.beat_run`.
4. Wire into `conductor._run_with_pool`, in this exact order (all under the run lock):
```python
await run_selfheal_migrations(pool)
store = SelfhealStore(pool)
await run_janitor(pool, store, repo_root=config.repo_root)
run_id = await store.insert_run(
    run_type=config.run_type, triggered_by=config.triggered_by
)
```
   and start the heartbeat with a small async context manager in the same module:
```python
@asynccontextmanager
async def _heartbeat(store: SelfhealStore, run_id: int) -> AsyncIterator[None]:
    """Stamp `runs.heartbeat_at` every minute so a dead run is reapable."""
    async def _beat() -> None:
        while True:
            await asyncio.sleep(_HEARTBEAT_S)
            await store.beat_run(run_id)

    task = asyncio.create_task(_beat(), name=f"selfheal-heartbeat-{run_id}")
    task.add_done_callback(_log_heartbeat_death)
    try:
        yield
    finally:
        task.cancel()
```
   wrapping the existing `async with asyncio.timeout(...)` block. `_log_heartbeat_death`
   ignores `CancelledError` and logs `logger.exception` for anything else (the task is
   supervised, never fire-and-forget).
5. Add a conductor-level test in `test_conductor.py`:
   `test_a_run_stamps_its_pid_and_reaps_a_dead_predecessor` — insert one stale `running` row
   with pid NULL and `started_at` 2 h back, run the conductor (doors closed), assert the stale
   row is `failed` and the new run row carries `pid = os.getpid()` and a non-null `heartbeat_at`.
6. Run: `uv run pytest tests/tooling/selfheal/engine -q` → **PASS**.
7. Commit: `feat(selfheal): startup janitor + run heartbeat (design §4.4)`.

**Definition of done:** on the LIVE DB the first run after deploy closes all 32 legacy
`running` rows (runs 35–70, pid NULL, 2026-08-06) with
`meta.failed_by = 'startup janitor: process dead, row reaped'`; verify after Execute with
`psql -d selfheal -tAc "SELECT count(*) FROM runs WHERE status='running' AND finished_at IS NULL"`
→ expect `0` (measured `32` at Plan time).

**Risk / rollback:** a janitor that reaps a LIVE run would corrupt accounting. Mitigations:
the run lock makes a second conductor impossible by construction; pid liveness is the primary
check; `PermissionError` counts alive; 10-minute age margin. Rollback = revert the commit
(the columns stay, unused).

---

## T3 — Preflight probe through the real fixer launch path

**Files:** `tooling/selfheal/engine/preflight.py` (NEW) ·
`tooling/selfheal/engine/launchers.py` · `tooling/selfheal/engine/claude_proc.py` ·
`tests/tooling/selfheal/engine/test_preflight.py` (NEW) ·
`tests/tooling/selfheal/engine/test_launchers.py` (extend) ·
`tests/tooling/selfheal/engine/test_claude_proc.py` (extend).

**Interfaces**
```python
# launchers.py
PREFLIGHT_PROMPT = "Health probe. Reply with exactly: OK"
PREFLIGHT_TIMEOUT_S = 180
PREFLIGHT_BUDGET_USD = 0.25

def build_preflight_launch(*, repo_root: Path) -> Launch: ...
# AMENDED at Execute 2026-08-11: `limits` was in the planned signature but has
# no honest use — the probe's three numbers (1 turn, $0.25, 180 s) are its own
# constants, and the frozen limits bind nothing here. A parameter kept "for
# later" is speculative (CLAUDE.md: no speculative abstraction), so both
# builders below take only what they use.

# preflight.py
PREFLIGHT_RETRY_DELAY_S = 30

@dataclass(frozen=True, slots=True)
class PreflightVerdict:
    kind: Literal["ok", "rate_limited", "dead"]
    detail: str

async def run_preflight(
    *, repo_root: Path, claude_bin: str
) -> tuple[PreflightVerdict, ClaudeOutcome]: ...
```
`run_preflight` returns the verdict AND the last outcome so the caller charges
`tally.charge(cost_usd=…, tokens=…)`. Classification: `outcome.ok` → `ok`; otherwise retry
once after `PREFLIGHT_RETRY_DELAY_S`; on the second failure classify
`f"{outcome.error or ''} {outcome.result_text}"` through `classify_error` — categories
`rate_limit` and `credit_limit` → `rate_limited`, everything else → `dead`.

`build_preflight_launch` reuses the fixer flag skeleton EXACTLY: `-p <prompt>`,
`--output-format json`, `--dangerously-skip-permissions`, `--model FIXER_MODEL_ATTEMPT_1`,
`--max-turns 1`, `--max-budget-usd 0.25`, `env_extra={"IS_SANDBOX": "1"}`, `cwd=repo_root`,
`timeout_s=PREFLIGHT_TIMEOUT_S`. NO `SELFHEAL_REPAIR_ID` (it edits nothing), no
`--disallowedTools` (nothing to deny at one turn with no lease).

`claude_proc.run_claude` change (nonzero-exit branch only):
```python
        if proc.returncode != 0:
            err = stderr.decode(errors="replace")[:300]
            out = stdout.decode(errors="replace")[:300]
            logger.warning(
                "claude_proc_nonzero_exit",
                returncode=proc.returncode,
                stderr=err,
                stdout=out,
            )
            return _failed(f"exit {proc.returncode}: {err} {out}".strip())
```

**TDD steps**
1. Failing tests:
   - `test_claude_proc.py::test_a_nonzero_exit_carries_the_process_output_in_the_error` —
     shim mode `crash` writes `segfault-ish stderr` to stderr and exits 3; assert
     `outcome.error.startswith("exit 3")` **and** `"segfault-ish" in outcome.error`.
     RED PROBE RUN AT PLAN: today `_failed(f"exit {proc.returncode}")` returns exactly
     `"exit 3"` (`claude_proc.py:144`), and `test_nonzero_exit_fails_closed` asserts
     `error == "exit 3"` — so this new assertion fails today, and the EXISTING test must be
     relaxed to `startswith("exit 3")` in the same commit (enumerated: `test_claude_proc.py:78`).
   - `test_launchers.py::test_the_preflight_launch_matches_the_fixer_flag_skeleton` — build
     both launches and assert every flag the fixer carries and the probe must share is in the
     probe's argv (`--dangerously-skip-permissions`, `--output-format json`, `--model`,
     `FIXER_MODEL_ATTEMPT_1`) and that `env_extra["IS_SANDBOX"] == "1"`; assert
     `"SELFHEAL_REPAIR_ID" not in launch.env_extra`. This is the drift-lock that keeps the
     probe dying where a fixer would die.
   - `test_preflight.py::test_a_healthy_binary_answers_ok` (shim mode ok) ·
     `test_a_dead_launch_path_is_classified_dead` (mode `crash`) ·
     `test_a_rate_limit_answer_is_classified_rate_limited` (mode `error` +
     `CLAUDE_SHIM_RESULT` carrying `rate limit`; note the `error` branch's `result` field is
     the shim's fixed `"stub failure"` — so this test instead monkeypatches
     `preflight.run_claude` with an async stub returning a failed `ClaudeOutcome` whose
     `error` says `"exit 1: Claude AI usage limit reached"`) ·
     `test_the_probe_retries_exactly_once_before_giving_up` (a stub counting calls; assert
     exactly 2 and that the second call happened — patch
     `preflight.PREFLIGHT_RETRY_DELAY_S` to 0 so the test never sleeps).
2. Run: `uv run pytest tests/tooling/selfheal/engine/test_preflight.py tests/tooling/selfheal/engine/test_launchers.py tests/tooling/selfheal/engine/test_claude_proc.py -q` → **FAIL**.
3. Implement, then re-run → **PASS**.
4. Commit: `feat(selfheal): preflight probe through the real fixer launch path (§4.1)`.

**Definition of done:** `run_preflight` returns `ok` against the shim in ~0 s; a `crash` shim
yields `dead` with the process output inside `detail`; the argv drift-lock is green.

**Risk / rollback:** a false `dead` defers a healthy Saturday (mitigated by the one retry and
the loud report). Rollback = revert; nothing else reads these symbols until T4.

---

## T4 — Cheap gates first + defer-to-night

**Files:** `tooling/selfheal/engine/conductor.py` · `tooling/selfheal/engine/interlocks.py` ·
`tests/tooling/selfheal/engine/test_interlocks.py` (extend) ·
`tests/tooling/selfheal/engine/test_conductor.py` (extend).

**Interfaces**
```python
# interlocks.py
RETRY_SCHEDULED_AT_KEY = "retry_scheduled_at"
RETRY_WINDOW_HOURS = 48
RETRY_MIN_LEAD_HOURS = 2
RETRY_HOUR_KYIV = 3

def next_retry_at(now: datetime) -> datetime:
    """The next 03:00 Europe/Kyiv at least RETRY_MIN_LEAD_HOURS ahead (pure)."""

def schedule_retry(run_id: int, when: datetime) -> bool:
    """Arm a transient systemd timer; False when systemd-run refused."""

def may_schedule_retry(last_iso: str | None, now: datetime) -> bool:
    """True when no retry was armed inside the trailing RETRY_WINDOW_HOURS (pure)."""
```
`schedule_retry` runs
`["systemd-run", f"--on-calendar={when:%Y-%m-%d %H:%M:%S} Europe/Kyiv",
  f"--unit=selfheal-retry-r{run_id}", "systemctl", "start", "selfheal-saturday.service"]`
with `capture_output=True, check=False, timeout=30`; nonzero → `logger.warning
("retry_schedule_failed", …)` and `False`. `OSError`/`subprocess.SubprocessError` are caught
the same way (the `revert_landed` precedent) — a missing systemd must never kill a run.

```python
# conductor.py
DeferReason = Literal["owner_claim_live", "preflight_dead", "preflight_rate_limited"]

async def _front_gates(
    config: ConductorConfig, tally: _Tally
) -> tuple[DeferReason, str] | None: ...
# AMENDED at Execute 2026-08-11: the planned `store` parameter is unused — the
# gates only read the checkout and the CLI; every DB write of the deferral
# happens in `_defer_run`, which does take the store.
async def _defer_run(
    config: ConductorConfig, store: SelfhealStore, run_id: int,
    tally: _Tally, reason: DeferReason, detail: str,
) -> None: ...
```
`_Tally` gains `deferred_reason: str | None = None`; `did_something` returns
`self.deferred_reason is not None or (planned + skipped + demoted + sweep_findings) > 0`
(C6). `_final_status` returns `"deferred"` when `tally.deferred_reason` is set and the status
is not already `failed`. `_finish_run_row` merges `{"deferred_reason": …, "deferred_detail": …}`
into the run meta when set.

**`_run_workload` new order** (the ONLY structural change; each step already exists):
```python
doors = await store.get_state("doors") or "unset"
if doors == "open":
    gate = await _front_gates(config, store, tally)
    if gate is not None:
        await _defer_run(config, store, run_id, tally, *gate)
        return
if not config.skip_estate_refresh:
    ...  # estate refresh, then the deterministic legs, works, retro stamps — unchanged
```
`_front_gates` runs the claim probe first (a subprocess, no tokens), then the preflight; it
charges the probe's cost to `tally.charge` and logs `preflight_started`/`preflight_completed`.
The pre-loop claim check at the bottom of `_run_workload` STAYS (both points, by design —
the works legs take 30–60 min and the owner can claim mid-run).

`_defer_run` behaviour, in order: set `tally.deferred_reason`; `logger.warning("run_deferred",
reason=…, detail=…)`; then, ONLY when `config.triggered_by == "timer"` and
`may_schedule_retry(await store.get_state(RETRY_SCHEDULED_AT_KEY), now)`, call
`schedule_retry` in a thread (`asyncio.to_thread`) and on success
`store.set_state(RETRY_SCHEDULED_AT_KEY, now.isoformat(), …)`. A run that REACHES the repair
loop deletes the key — implemented as `store.set_state(RETRY_SCHEDULED_AT_KEY, "", …)`? NO:
add `SelfhealStore.clear_state(key)` (`DELETE FROM state WHERE key = $1`) so the absent key
means "no retry armed" exactly as the design says, and call it right before
`_run_repair_loop`.

**TDD steps**
1. Failing tests:
   - `test_interlocks.py::test_next_retry_at_is_the_next_kyiv_three_am_two_hours_ahead` —
     parametrized over three `now` values built with `datetime(..., tzinfo=KYIV)`:
     01:00 → same day 03:00; 02:30 → NEXT day 03:00 (less than 2 h lead); 20:00 → next day
     03:00. Assert `.hour == 3` and `.tzinfo is KYIV` on every result.
   - `test_interlocks.py::test_may_schedule_retry_caps_one_per_48h` — None → True;
     an ISO 47 h old → False; 49 h old → True; junk string → True (fail-OPEN here is correct:
     the weekly timer is the backstop and a junk key must not permanently disarm the retry) —
     implement with a `try/except ValueError` around `datetime.fromisoformat`.
   - `test_interlocks.py::test_schedule_retry_builds_the_zone_qualified_calendar_argument` —
     monkeypatch `interlocks.subprocess.run` with a recorder; assert the argv contains
     `--on-calendar=2026-08-12 03:00:00 Europe/Kyiv` verbatim and
     `--unit=selfheal-retry-r42`, and that a returncode 1 answer yields `False`.
   - `test_conductor.py::test_a_dead_preflight_defers_before_any_works_leg` — monkeypatch
     `conductor_mod.run_preflight` to return a `dead` verdict; run with `skip_works=False`
     and a works spy (`monkeypatch.setattr(works_mod, "run_works", _boom)` where `_boom`
     raises `AssertionError`); assert `summary.status == "deferred"`, the run row's
     `meta.deferred_reason == "preflight_dead"`, `planned == done == skipped == 0`, the
     `report_pending_run` state key names this run, and `_boom` never fired.
   - `test_conductor.py::test_a_deferred_timer_run_arms_exactly_one_retry` — same setup with
     `triggered_by="timer"`; a recorder patched over `conductor_mod.schedule_retry`; assert
     one call, then run a SECOND deferring run and assert NO second call (the state key caps
     it) and that the log carries `retry_already_armed`.
   - `test_conductor.py::test_a_manual_deferred_run_never_arms_a_retry` — `triggered_by="owner"`;
     assert the recorder was never called and the summary still says `deferred`.
   - `test_conductor.py::test_a_run_that_reaches_the_repair_loop_clears_the_retry_key` —
     doors open, healthy preflight stub, one green repair; assert
     `await store.get_state(RETRY_SCHEDULED_AT_KEY) is None`.
   - `test_conductor.py::test_a_doors_closed_run_never_probes_the_fixer_path` — patch
     `run_preflight` with a raiser; run with doors closed; assert the run completes (the probe
     is skipped entirely).
2. Run the two files → **FAIL** (no `_front_gates`, no `next_retry_at`).
3. Implement. Keep `_run_workload` ≤ ~35 statements by putting ALL the deferral logic in
   `_defer_run` (forecast below).
4. Run: `uv run pytest tests/tooling/selfheal -q` → **PASS**.
5. Commit: `feat(selfheal): cheap gates first + defer-to-night (§4.2)`.

**Definition of done:** a simulated dead environment produces a `deferred` run row with a
named reason, zero works spend, a raised report flag and exactly one armed retry; a manual run
in the same state defers WITHOUT arming anything; the printed CLI line names the reason
(extend `_main`'s `print` with `f"{summary.status}"` already covering it plus
`deferred_reason` when set).

**Risk / rollback:** a deferral loop (defer → retry → defer). Bounded by the 48 h state key
plus the weekly timer; `schedule_retry` failure degrades to a warning. Rollback = revert;
the machine returns to today's "run everything, skip late" behaviour.

**Lint forecast:** `_run_workload` 31 → ~35 statements / 4 → 6 branches (cap 50/12);
`_run_with_pool` 30 → ~36 / 6 → 8 after T2+T10; `_defer_run` new ≈ 16/4. No suppression.

---

## T5 — Honest attempt accounting, repo lane

**Files:** `tooling/selfheal/engine/claude_proc.py` · `tooling/selfheal/engine/conductor.py` ·
`tests/tooling/selfheal/conftest.py` (shim `error` mode) ·
`tests/tooling/selfheal/engine/test_claude_proc.py` · `test_conductor.py`.

**Interfaces**
```python
# claude_proc.py
def is_env_death(outcome: ClaudeOutcome) -> bool:
    """The process died without doing ANY paid work (§4.3)."""
    return not outcome.ok and outcome.tokens == 0 and outcome.error != "timeout"

# conductor.py
ENV_DEATH_CAP = 4
CONSECUTIVE_ENV_DEATHS_ABORT = 2

@dataclass(frozen=True, slots=True)
class AttemptOutcome:
    kind: Literal["done", "failed", "env_death"]
    verdict_reason: str | None = None
```
`_Tally` gains `env_deaths_in_a_row: int = 0`.

`_attempt_repair` returns `AttemptOutcome` instead of `bool`: every current `return False`
becomes `return AttemptOutcome(kind="failed", verdict_reason=<reason or None>)`; every
`return True` becomes `AttemptOutcome(kind="done")`; a fixer or verifier outcome for which
`is_env_death(...)` is True returns `AttemptOutcome(kind="env_death")` AFTER
`store.merge_repair_meta(repair_id, {"env_deaths": n + 1, "last_env_death_run": run_id})`
and WITHOUT `record_attempt_result`.

`_process_repair`:
```python
for attempt in range(repair.attempts + 1, limits.attempts_per_repair + 1):
    if _budget_exhausted(context): ...            # unchanged
    outcome = await _attempt_repair(context, repair, spec, attempt, worker_n, reason)
    if outcome.kind == "done":
        context.tally.env_deaths_in_a_row = 0
        return
    if outcome.kind == "env_death":
        await _note_env_death(context, repair)     # cap + run fuse; NO _demote
        return
    context.tally.env_deaths_in_a_row = 0
    reason = outcome.verdict_reason or reason      # T8 threads this into attempt 2
await _demote(context, repair, limits.attempts_per_repair)
```
`_note_env_death` increments the tally counter, parks the row `waiting` with
`meta.env_death_cap=True` when `meta.env_deaths` reaches `ENV_DEATH_CAP`, and sets
`tally.limit_hit = "env"` when `env_deaths_in_a_row >= CONSECUTIVE_ENV_DEATHS_ABORT`
(the scheduler then drains the remainder into `skipped`, exactly as it does for `budget`).
`_final_status` maps `limit_hit == "env"` → `"failed"`.

**Verifier half:** in `_verify_and_land`, right after `_ask_verifier` returns and the tally is
charged:
```python
    if is_env_death(verifier):
        logger.warning("repair_verifier_env_death", repair_id=repair.repair_id)
        return AttemptOutcome(kind="env_death")
```
— BEFORE the `green`/red branch, so an empty verifier answer caused by a dead process is never
booked as an honest red (C12).

**Extraction to keep `_verify_and_land` under the branch cap:** move the red-path recording
(the `record_attempt_result` + `merge_repair_meta(verdict_reason)` + log) into
`_record_red(context, repair, attempt, verifier, action, reason) -> AttemptOutcome`.
Forecast: `_verify_and_land` 29→~28 statements, 9→10 branches; `_record_red` ≈ 8/2.

**Shim contract (C3):** in `tests/tooling/selfheal/conftest.py`, the `error` branch's JSON
gains `"modelUsage":{"claude-sonnet-5":{"inputTokens":10,"outputTokens":5,"costUSD":0.01}}`
so it models a session that DID work and then failed. Docstring line added to the fixture:
`error` = a REAL failed attempt, `crash` = an ENV death (exit 3, no tokens).

**BLAST list — every test that reads a shim failure mode, re-checked:**
| Test | Mode | Effect |
|---|---|---|
| `test_conductor.py:643 test_failed_fixer_never_counts_as_done` | error | UNCHANGED behaviour once the shim carries tokens (still demotes to `waiting`). |
| `test_home_estate_fix.py:355 test_a_fixer_session_failure_restores_the_partial_edit` | error | UNCHANGED for the same reason (T6 keeps the home tri-state consistent). |
| `test_claude_proc.py:43 test_is_error_payload_is_not_ok` | error | Asserts only `ok is False` — unaffected. |
| `test_claude_proc.py:73 test_nonzero_exit_fails_closed` | crash | Asserts `cost 0.0 / tokens 0` — this is now ALSO the env-death fixture; the `error ==` assertion is relaxed to `startswith` in T3. |
| `test_conductor.py:422` (garbage) · `:446`, `:836` (hang) | — | Works legs / timeout paths, outside the attempt loop. |
| `test_packages.py:134,204` | error | The package lane exits before the JSON branch (`--version` / `plugin`) — unaffected. |

**TDD steps**
1. Failing tests:
   - `test_claude_proc.py::test_is_env_death_truth_table` — parametrized over four outcomes:
     ok=True → False; ok=False/tokens=0/error="timeout" → False; ok=False/tokens=0/error="exit 1: …"
     → True; ok=False/tokens=15/error="is_error" → False.
   - `test_conductor.py::test_a_spawn_death_consumes_no_attempt_and_leaves_the_row_open` —
     seed one repair, doors open, `CLAUDE_SHIM_MODE=crash`; assert the repair row is still
     `status='open'` with `attempts == 0`, `meta.env_deaths == 1`, `summary.demoted == 0`.
     **RED PROBE (Plan, code-level):** today `_attempt_repair` returns False on
     `not fixer.ok` (`conductor.py:775-779`) and `_process_repair` demotes after the loop
     (`conductor.py:683`), so the row lands `waiting` with `attempts == 2` — the new assertion
     cannot pass against current code.
   - `test_conductor.py::test_two_consecutive_env_deaths_abort_the_run` — seed two repairs,
     `crash` mode; assert `summary.limit_hit == "env"`, `summary.status == "failed"`, and both
     rows still `open`.
   - `test_conductor.py::test_the_fourth_env_death_parks_the_row_for_re_equip` — pre-set
     `meta.env_deaths = 3` via SQL, `crash` mode; assert the row is `waiting` with
     `meta.env_death_cap is True`.
   - `test_conductor.py::test_a_real_failed_attempt_still_burns_one` — `error` mode (now
     token-carrying); assert `attempts == 2` and `status == 'waiting'` (the existing
     `test_failed_fixer_never_counts_as_done` already covers this; extend it with the
     `attempts` assertion rather than adding a twin).
2. Run → **FAIL**. 3. Implement. 4. Run `uv run pytest tests/tooling/selfheal -q` → **PASS**.
5. Commit: `feat(selfheal): env deaths consume no attempt (§4.3)`.

**Definition of done:** a run whose every fixer dies at spawn ends with the queue untouched
(`attempts` unchanged, rows `open`), `limit_hit='env'`, and no `demoted` count — the exact
opposite of run 71's `demoted: 12`.

**Risk / rollback:** a row that reliably kills the CLI would loop forever — bounded by
`ENV_DEATH_CAP`. A genuine one-turn failure with zero tokens is now retried next Saturday
instead of demoted; accepted by design (§2 fork 3). Rollback = revert the commit.

---

## T6 — Honest attempt accounting, home lane

**Files:** `tooling/selfheal/engine/home_estate.py` ·
`tests/tooling/selfheal/engine/test_home_estate_fix.py` · `test_home_estate_audit.py`.

The home lane imports `is_env_death`, `ENV_DEATH_CAP` and `CONSECUTIVE_ENV_DEATHS_ABORT` from
their homes (`claude_proc.py` / a new `engine/attempts.py`? NO — import the two conductor
constants through `TYPE_CHECKING`-free duplication is forbidden: put `ENV_DEATH_CAP` and
`CONSECUTIVE_ENV_DEATHS_ABORT` in **`claude_proc.py` beside `is_env_death`** so BOTH lanes
import them from one module and the conductor's one-way arrow is preserved).

`HomeOutcome` gains `"env_death"`. `run_passport_audit` and `_fix_in_worktree` return it when
`is_env_death(outcome)` instead of `_record_failed_attempt` / `_restore_and_fail`
(the home fixer's restore STILL runs — the estate must return to its pre-attempt state; only
the ATTEMPT is not recorded). `_work_one` treats `env_death` like the repo lane: break the
loop, no `_demote_home`, bump `meta.env_deaths`, park at the cap.

**TDD steps**
1. Failing tests:
   - `test_home_estate_fix.py::test_a_home_spawn_death_consumes_no_attempt` — `crash` mode +
     `CLAUDE_SHIM_HOME_WRITE` pointing inside the skill; assert the row stays `open` with
     `attempts == 0`, `meta.env_deaths == 1`, and the skill file is byte-identical to
     `_ORIGINAL` (the restore still ran).
   - `test_home_estate_audit.py::test_an_audit_spawn_death_consumes_no_attempt` — same shape
     on the audit branch.
2. Run → **FAIL**. 3. Implement. 4. Run the two files → **PASS**.
5. Commit: `feat(selfheal): env-death accounting for the home lane (§4.3)`.

**Definition of done:** both lanes share ONE `is_env_death` and one cap pair; a parametrized
test over both lanes proves identical accounting.

**Risk / rollback:** the home restore path is the delicate one — the tests assert the file is
restored on every env-death branch. Rollback = revert.

---

## T7 — Ready-queue scheduler replaces the barrier waves

**Files:** `tooling/selfheal/engine/scheduler.py` (NEW) ·
`tooling/selfheal/engine/repair_queue.py` · `tooling/selfheal/engine/conductor.py` ·
`tests/tooling/selfheal/engine/test_scheduler.py` (NEW) ·
`tests/tooling/selfheal/engine/test_repair_queue.py` · `test_properties.py`.

**Interfaces**
```python
# repair_queue.py  (beside `overlaps`, which is REUSED)
def conflict_paths(repair: QueuedRepair, grants: tuple[str, ...]) -> frozenset[str]:
    """The declared path plus every prescription grant — the row's lease set."""

def pick_next_ready(
    pending: Sequence[frozenset[str]], in_flight: Iterable[str]
) -> int | None:
    """Index of the FIRST pending row conflicting with nothing in flight (pure)."""

# scheduler.py
async def run_ready_queue[T](
    items: Sequence[T],
    *,
    workers: int,
    conflict_key: Callable[[T], frozenset[str]],
    process: Callable[[T, int], Awaitable[None]],
    should_stop: Callable[[], bool],
    on_skipped: Callable[[Sequence[T]], None],
) -> None:
    """Pull scheduler: a freed worker takes the next non-conflicting item."""
```
Mechanics: one `asyncio.Condition`; `pending` is a list preserving D22 order; `in_flight` is a
`set[str]` of leased paths. Each of `workers` tasks loops: under the condition, pick via
`pick_next_ready`; if none eligible but work is in flight → `await cond.wait()`; if `pending`
is empty or `should_stop()` → drain the remainder through `on_skipped` ONCE and exit. On
completion: release the paths, `notify_all()`. All workers live in ONE `asyncio.TaskGroup`.
`process` is `functools.partial(_process_repair, context)`-shaped: `(item, worker_n)`.

`conductor._run_repair_loop` replaces the batching block with:
```python
    await run_ready_queue(
        ready,
        workers=config.limits.concurrent_fixers,
        conflict_key=lambda r: conflict_paths(r, _grants_for(context, r)),
        process=lambda r, worker_n: _process_repair(context, r, worker_n),
        should_stop=lambda: tally.limit_hit is not None,
        on_skipped=lambda rest: setattr(tally, "skipped", tally.skipped + len(rest)),
    )
```
(the executor writes these as named inner `def`s, not lambdas with side effects — the
`setattr` form above is illustrative of the CONTRACT, not the code to copy).

**Deletion completeness for `batch_by_nonoverlap` — all FOUR sites (C9):**
`repair_queue.py:306` (definition — deleted) · `conductor.py:78,653` (import + call —
replaced) · `test_repair_queue.py:14,182-191` (two unit tests — replaced by
`pick_next_ready` tests) · `test_properties.py:20,120-133` (hypothesis property — rewritten
over `pick_next_ready`). Re-run before commit:
`grep -rn "batch_by_nonoverlap" --include='*.py' --include='*.md' . | grep -v docs/development`
must return nothing.

**TDD steps**
1. Failing tests:
   - `test_repair_queue.py::test_pick_next_ready_skips_a_conflicting_row_and_takes_the_next` —
     pending `[{"a"}, {"a"}, {"b"}]`, in_flight `{"a"}` → index 2; in_flight empty → 0;
     everything conflicting → None.
   - `test_repair_queue.py::test_conflict_paths_includes_the_grants` — a repair declaring
     `.claude/skills/dry` with grants `("tooling/dry",)` → `frozenset({".claude/skills/dry",
     "tooling/dry"})`.
   - `test_scheduler.py::test_a_freed_worker_pulls_the_next_row_without_waiting_for_a_straggler`
     — the ONE test that proves the phase's wall-clock claim: 4 items, `workers=2`, item 0's
     `process` awaits an `asyncio.Event` that the test sets only after items 1–3 have all
     recorded their start; assert every item started (no deadlock) and that item 3 started
     BEFORE item 0 finished. No `sleep` anywhere — the ordering is proven by events.
   - `test_scheduler.py::test_two_overlapping_rows_never_run_concurrently` — items with the
     same conflict path; a shared counter asserts max concurrency 1 for that pair while a
     third, disjoint item runs in parallel.
   - `test_scheduler.py::test_should_stop_drains_the_remainder_into_skipped_once` — a
     `should_stop` that flips True after the first completion; assert `on_skipped` was called
     exactly once with the exact remainder.
   - `test_properties.py` — replace the retired batching property with
     `test_pick_next_ready_never_returns_a_conflicting_row` over generated path sets:
     for any `pending`/`in_flight`, the returned index (when not None) has an empty
     intersection with `in_flight`, and None implies EVERY pending row intersects it.
   - `test_conductor.py::test_the_repair_loop_still_merges_one_at_a_time` — two green repairs
     on DIFFERENT artifacts; assert both landed and that `context.merge_lock` was honoured by
     asserting the two commits are ancestors in one line (`git rev-list --count master` grew
     by exactly 2 and `git log --format=%s` holds both fix subjects).
2. Run → **FAIL** (ModuleNotFoundError for `scheduler`; `pick_next_ready` missing).
3. Implement; delete `batch_by_nonoverlap`; re-grep.
4. Run: `uv run pytest tests/tooling/selfheal -q` → **PASS**.
5. Commit: `refactor(selfheal): ready-queue scheduler replaces barrier waves (§4.6)`.

**Definition of done:** the straggler test proves a freed worker does not idle; the no-overlap
property holds; `batch_by_nonoverlap` exists nowhere; the merge-one-at-a-time, budget-stop and
worker-slot invariants are each pinned by a named test.

**Risk / rollback:** a scheduler bug could serialize silently (looks green) or deadlock. The
straggler test is the anti-serialization pin; the TaskGroup + condition shape cannot leak a
worker (structured concurrency). Rollback = revert the commit (the old batching returns with
its tests, which are in the same commit).

---

## T8 — Attempt 2 receives the verifier's rejection REASON

**Files:** `tooling/selfheal/engine/launchers.py` · `tooling/selfheal/engine/repair_queue.py` ·
`tooling/selfheal/engine/conductor.py` · `tooling/selfheal/engine/home_estate.py` ·
`tests/tooling/selfheal/engine/test_launchers.py` · `test_conductor.py` ·
`test_repair_queue.py`.

**Interfaces**
```python
# repair_queue.py
@dataclass(frozen=True, slots=True)
class QueuedRepair:
    ...
    verdict_reason: str | None = None      # read from meta->>'verdict_reason'

# launchers.py
REJECTION_REASON_MAX = 1500

def _rejection_block(reason: str | None) -> str: ...   # "" when there is none
```
`_FIXER_PROMPT` gains a `{rejection}` slot directly under `PROBE`. Rendered text (verbatim —
this wording is the LOCKED anti-anchoring decision, not styling):
```
A PREVIOUS ATTEMPT WAS REJECTED by the zero-context verifier. The rejection
reason — fix exactly this, then re-check the whole prescription:
{reason}
You are deliberately NOT shown the failed diff — approach the task fresh; do
not try to reconstruct the previous attempt.
```
`build_fixer_launch` and `build_home_fixer_launch` read the reason FROM
`repair.verdict_reason` — AMENDED at Execute 2026-08-11: the planned
`rejection_reason` parameter pushed both builders (and the home lane's
`_fix_in_worktree`) to 9 arguments, one over the house PLR0913 cap of 8, and
the cap is fixed by extraction, never `# noqa`. The row already carries the
field, so the callers pass `replace(repair, verdict_reason=fresh)` when this
run produced a newer refusal — no new parameter anywhere, one source for the
value, and both lanes stay identical.

Threading: `_process_repair` keeps `reason = repair.verdict_reason` before the loop and
replaces it with each attempt's fresh `outcome.verdict_reason` when present (see T5's loop),
passing it into `build_fixer_launch(..., rejection_reason=reason)` via `_attempt_repair`'s new
parameter. The home lane threads the same value through `_work_one` → `run_home_content_fix`
→ `_fix_in_worktree`.

**TDD steps**
1. Failing tests:
   - `test_launchers.py::test_attempt_two_carries_the_stored_rejection_reason` (both lanes,
     parametrized over `build_fixer_launch` / `build_home_fixer_launch`): the prompt contains
     `"A PREVIOUS ATTEMPT WAS REJECTED"` and the reason text.
   - `test_launchers.py::test_attempt_one_without_a_reason_carries_no_rejection_block` —
     the marker string is absent.
   - `test_launchers.py::test_the_rejection_reason_is_capped` — a 4000-char reason renders
     ≤ `REJECTION_REASON_MAX` characters of it and the prompt still contains the
     "approach the task fresh" line.
   - `test_repair_queue.py::test_a_queued_row_carries_its_stored_verdict_reason` — DB test:
     seed a repair, `merge_repair_meta(id, {"verdict_reason": "missing part 2"})`, fetch and
     assert `verdict_reason == "missing part 2"`.
   - `test_conductor.py::test_a_cross_run_retry_carries_the_previous_refusal` — seed a row
     with `attempts=1` and `meta.verdict_reason`; run with a sentinel; assert the FIRST
     launched fixer prompt in the sentinel file contains the stored reason (and that the
     attempt number is 2 — the loop starts at `repair.attempts + 1`).
2. Run → **FAIL**. 3. Implement. 4. Run → **PASS**.
5. Commit: `feat(selfheal): attempt 2 gets the verifier's rejection reason (§4.10)`.

**Definition of done:** every attempt-2 prompt (both lanes, in-run and cross-run) carries the
REASON and never a diff; attempt 1 carries neither.

**Risk / rollback:** a verifier that pastes diff hunks into `reason` would smuggle the
artifact back in. Bounded by the 1500-char cap and the explicit "approach fresh" line;
mechanically the diff cannot leak (each attempt's worktree is fresh from master and the failed
branch is deleted in `_attempt_repair`'s `finally`). Rollback = revert.

---

## T9 — Catch-up report stamp

**Files:** `tooling/selfheal/store.py` · `tests/tooling/selfheal/test_store.py`.

**Interface (SQL is the contract):**
```sql
WITH touched AS (
  UPDATE repairs SET meta = meta || jsonb_build_object('reported_at', now()::text)
  WHERE meta ->> 'reported_at' IS NULL
    AND jsonb_typeof(meta) = 'object'
    AND status IN ('fixed', 'reverted', 'waiting', 'closed', 'decoy')
    AND (run_id IS NOT NULL OR status = 'fixed')
  RETURNING id, run_id
)
SELECT count(*), array_remove(array_agg(DISTINCT run_id), NULL) FROM touched
```
The metric row keeps `meta.run_id` = the FLAGGED run and gains
`meta.runs_covered` = the distinct run ids stamped; the `DELETE FROM state` clear and the
one-transaction contract are unchanged (G4).
`equip_repair` gains `meta = meta - 'reported_at'` in its `UPDATE` so a revived row's next
outcome is news again.

**TDD steps**
1. Extend `test_store.py::test_mark_report_shown_stamps_and_clears_atomically` (KEEP the name
   — `.claude/rules/selfheal.md:86` cites it) with:
   - two rows on an OLDER run + one row on the flagged run → all three stamped, `stamped == 3`;
   - one `fixed` row with `run_id IS NULL` → stamped (C1);
   - one `closed` row with `run_id IS NULL` → NOT stamped;
   - one `open` row → NOT stamped;
   - one row whose `meta` is a jsonb ARRAY → NOT stamped and NOT corrupted (C2);
   - the metric's `meta.runs_covered` lists both run ids.
2. Add `test_store.py::test_equipping_a_revived_row_clears_its_reported_stamp`.
3. Run: `uv run pytest tests/tooling/selfheal/test_store.py -q` → **FAIL**
   (**RED PROBE (Plan, code-level):** `store.py:578-585` scopes the UPDATE to `WHERE run_id = $1`,
   so an older run's rows are untouched by construction).
4. Implement. 5. Re-run → **PASS**.
6. Commit: `feat(selfheal): the report drains every unreported row (§4.5)`.

**Definition of done (measured on the LIVE DB after deploy):** the first report call stamps
**77** rows (44 terminal-with-a-run + 33 `fixed` without one — counted at Plan on 2026-08-11;
re-count at Execute with the queries in §7) and `.claude/hooks/session-start.sh`'s
`unreported-fixed` reads **0** afterwards. That total assumes T12 has already repaired the
five malformed metas — two of them (738, 764) are `fixed` rows inside this set, and the
`jsonb_typeof(meta) = 'object'` guard would otherwise (correctly) leave them unstamped and the
counter at 2. Every stamped row is rendered IN FULL in that first report (owner ruling, C14) —
the stamp set and the render set are the same set, with nothing collapsed into a counter.

**Risk / rollback:** stamping rows the report never rendered (the honesty ceiling the report
always had). Mitigated by ONE canonical set living in the store method, which the rule text
(T14) instructs the session to render verbatim. Rollback = revert.

---

## T10 — Breaker leg B, mechanized

**Files:** `tooling/selfheal/retro.py` · `tooling/selfheal/engine/conductor.py` ·
`tests/tooling/selfheal/test_retro.py` · `tests/tooling/selfheal/engine/test_conductor.py`.

**Interfaces**
```python
# retro.py
BREAKER_QUALITY_FAILURES_7D = 3
BREAKER_WINDOW_DAYS = 7
FRESHNESS_ROT_CLASSES = frozenset({"skill_content_stale", "rot_ttl_expired"})
RECURRENCE_UNRELIABLE_CLASSES = frozenset({"rot_symbol_drift"})

async def breaker_leg_b(
    pool: asyncpg.Pool, *, now: datetime
) -> tuple[int, tuple[int, ...]]:
    """Count + ids of quality failures in the trailing window (§4.8)."""
```
SQL (one query, `$1` params):
```sql
SELECT id FROM repairs
WHERE updated_at > $1::timestamptz - make_interval(days => $2::int)
  AND (status = 'reverted'
       OR (outcome = 'recurred' AND NOT (repair_class = ANY($3::text[]))))
ORDER BY id
```
with `$3` = `sorted(FRESHNESS_ROT_CLASSES | RECURRENCE_UNRELIABLE_CLASSES)`. `status='decoy'`
is excluded by construction (migration 005 — a decoy is never `reverted`).

Conductor close-out, in the `finally` right after `evaluate_decoys`, in its OWN guarded helper
`_evaluate_breaker_leg_b(store, pool, run_id, tally)`:
record metric `breaker_leg_b_count` EVERY run (scope `estate`, value = count,
`meta.repair_ids`), and when `count >= BREAKER_QUALITY_FAILURES_7D` and the doors are open →
`set_state("doors", "closed", reason=f"breaker leg B: {count} quality failures in 7d (repairs {ids})", changed_by=f"run-{run_id}")`
+ `tally.breaker_tripped = True` + `logger.warning("breaker_tripped", leg="b", …)`.

**TDD steps**
1. Failing tests in `test_retro.py`:
   - `test_breaker_leg_b_counts_reverts_and_real_recurrences` — seed 1 reverted + 1
     `wording` recurred inside the window → count 2 with both ids.
   - `test_breaker_leg_b_carves_out_fact_rot_and_drift_recurrences` — seed 27
     `skill_content_stale` + 1 `rot_symbol_drift` recurrences → count 0.
   - `test_breaker_leg_b_ignores_rows_outside_the_window` — a reverted row `updated_at`
     8 days back → not counted.
   - `test_breaker_leg_b_always_counts_a_revert_whatever_its_class` — a reverted row of class
     `skill_content_stale` → counted (the carve-out is recurrence-only).
2. `test_conductor.py::test_three_quality_failures_close_the_doors` — seed three reverted rows
   inside the window, run with doors open, assert `state.doors == 'closed'`, the reason names
   the ids, `summary.breaker_tripped is True`, and a `breaker_leg_b_count` metric row exists.
   Plus `test_a_clean_week_records_the_metric_and_leaves_the_doors_open`.
3. Run → **FAIL** (ImportError: `breaker_leg_b`).
4. Implement. 5. Re-run → **PASS**.
6. Commit: `feat(selfheal): breaker leg B counts quality failures (§4.8)`.

**Definition of done + first-deploy safety:** re-run BOTH live queries at Execute before the
commit and paste the numbers into the task's evidence line (measured at Plan 2026-08-11:
reverts-in-7d = **0**, countable recurrences = **1** (repair 294, class `wording`), raw
recurred = 27 `skill_content_stale` + 1 `wording` → leg B computes **1**, no trip):
```
psql -d selfheal -tAc "SELECT count(*) FROM repairs WHERE status='reverted' AND updated_at > now()-interval '7 days'"
psql -d selfheal -tAc "SELECT count(*) FROM repairs WHERE outcome='recurred' AND updated_at > now()-interval '7 days' AND repair_class NOT IN ('skill_content_stale','rot_ttl_expired','rot_symbol_drift')"
```
If their sum is ≥ 3 at Execute, STOP and report to the owner before wiring the trip — the
first run would close the doors on data this phase did not judge.

**Risk / rollback:** a wrongful trip closes the doors (fails SAFE — the machine goes dormant
and one owner word reopens it). Blindness risk is bounded: REVERTS always count. Rollback =
revert + `psql -d selfheal -c "UPDATE state SET value='open' WHERE key='doors'"` (owner's
word required — the reopening is his alone).

---

## T11 — Checker `_CITATION` boundary fix

**Files:** `tooling/selfheal/checker.py` · `tests/tooling/selfheal/test_checker.py`.

**Change (one line):**
```python
_CITATION = re.compile(
    r"(?<![\w./-])"
    r"(?:\.claude|ai|apps|libs|tests|tooling|scripts|docs|db)"
    r"/[\w./-]+\.(?:py|md|sh|sql|json|toml|yaml)"
    r"(?![\w])"
)
```

**TDD steps**
1. Failing tests:
   - `test_checker.py::test_a_longer_extension_never_yields_a_phantom_citation` — the LIVE
     line, verbatim:
```python
    line = "re-stamp `.claude/approved-config.sha256`; journal + own commit."
    assert cited_paths(line) == ()
```
     **RED PROBE RUN AT PLAN (live):** `_CITATION.findall` over
     `.claude/rules/selfheal.md` today returns `['.claude/approved-config.sh']`; with the
     boundary appended it returns `[]`, and a diff of the FULL extraction set over that file
     loses exactly that one phantom and gains nothing.
   - `test_checker.py::test_a_real_sh_citation_still_extracts` — `"see .claude/hooks/x.sh now"`
     → `('.claude/hooks/x.sh',)`; and a trailing-punctuation case
     `"see tooling/dry/check.sh."` → still extracted (`.` is not `\w`).
   - `test_checker.py::test_the_fixed_regex_only_ever_loses_phantoms` — the corpus guard the
     hand-off asks for: walk every registered artifact text reachable from the repo
     (`for path in sorted(Path('.claude/rules').rglob('*.md')) + [Path('CLAUDE.md')]`, plus
     every `.claude/hooks/*.sh`), extract with the OLD pattern (rebuilt inline in the test
     from the same alternation, WITHOUT the boundary) and the NEW one, and assert every lost
     token is a strict prefix of a longer token that the new set still yields — i.e. only
     phantoms disappear.
2. Run: `uv run pytest tests/tooling/selfheal/test_checker.py -q` → **FAIL**.
3. Implement. 4. Re-run → **PASS**.
5. Commit: `fix(selfheal): the citation regex no longer invents a phantom .sh (§4.9)`.

**Definition of done:** the three live phantom rows (550, 551, 784) can no longer be re-seeded;
the corpus diff shows losses are phantoms only.

**Risk / rollback:** a too-strict boundary could drop REAL citations. The corpus test is the
proof; rollback = revert (the checker returns to today's over-extraction).

---

## T12 — Data-op: close the phantom rows, repair the malformed metas

**Files:** none in the repo — this is a DB operation, executed once, journaled.
**Runs AFTER T11 is committed** (the reason text cites its commit sha).

**Steps (each a single `psql -d selfheal -c "..."`, run one at a time, output pasted into the
task evidence):**
1. Re-list the affected rows (they may have moved since Plan):
```
psql -d selfheal -c "SELECT r.id, r.status, a.path FROM repairs r JOIN artifacts a ON a.id=r.artifact_id WHERE r.repair_class='rot_symbol_drift' AND r.status IN ('open','waiting') ORDER BY r.id"
```
2. For EACH listed row, verify with the FIXED regex that its artifact no longer yields the
   cited path (never close a row whose citation is real):
```
uv run python -c "
from pathlib import Path
from tooling.selfheal.checker import cited_paths
p='<artifact path>'
print([c for c in cited_paths(Path(p).read_text(encoding='utf-8')) if not Path(c).exists()])
"
```
   An EMPTY list is the licence to close that row.
3. Repair the five malformed metas (ids 550, 738, 764, 780, 801 — re-list first with
   `SELECT id, jsonb_typeof(meta) FROM repairs WHERE jsonb_typeof(meta) <> 'object'`).
   For each, read the current value, hand-merge both halves into ONE object, and write it with
   an explicit cast:
```
psql -d selfheal -c "UPDATE repairs SET meta = '<merged object json>'::jsonb, updated_at = now() WHERE id = <id>"
```
   Then verify: `SELECT count(*) FROM repairs WHERE jsonb_typeof(meta) <> 'object'` → `0`.
   Preserve every key both halves carried (`blocked_on`, `seed_key`, `verdict_reason`,
   `reported_at`, `priority`, …) — a dropped `seed_key` would let the checker re-seed the row.
4. Close each confirmed-phantom row through the store (never raw SQL — the close_label /
   close_reason CHECK lives there):
```
uv run python -c "
import asyncio
from tooling.selfheal.db.pool import open_selfheal_pool
from tooling.selfheal.model import CloseLabel
from tooling.selfheal.store import SelfhealStore

async def main() -> None:
    async with open_selfheal_pool() as pool:
        store = SelfhealStore(pool)
        for rid in (550, 551, 784):
            await store.close_repair(
                rid,
                label=CloseLabel.OBSOLETE,
                reason=(
                    'phantom citation: the checker regex extracted '
                    '.claude/approved-config.sh out of the correct .sha256 '
                    'citation; regex fixed in <T11 commit sha> — the artifact '
                    'was never wrong'
                ),
            )
asyncio.run(main())
"
```
5. Journal the data-op:
```
uv run python -m tooling.selfheal.journal --evidence "..." --class engine_data_op --artifact tooling/selfheal/checker.py
```
   (read `tooling/selfheal/journal.py::_parse_args` for the exact flags before running).

**Definition of done:** `SELECT id, status FROM repairs WHERE id IN (550,551,784)` → all
`closed`; `SELECT count(*) FROM repairs WHERE jsonb_typeof(meta) <> 'object'` → `0`;
a journal row records the operation.

**Risk / rollback:** closing a row whose citation is REAL. Step 2 is the gate — no row closes
without an empty missing-citation list. There is no rollback for a DB write, which is why each
statement is run and verified one at a time.

---

## T13 — Doctrine riders, code half

**Files:** `tooling/selfheal/engine/launchers.py` ·
`tests/tooling/selfheal/engine/test_launchers.py`.

```python
FRESHNESS_CLASSES: frozenset[str] = frozenset({"skill_content_stale", "rot_ttl_expired"})

_FRESHNESS_LINE = (
    "FRESHNESS POLICY: this repair is about a fact the world moved. Prefer "
    "converting the claim into a POINTER to its live source (or a check made at "
    "use time) over refreshing the number — a restated number is a repair the "
    "machine will make again at the next TTL."
)
```
Rendered into `_fixer_prompt` for those classes only (a new `{freshness}` slot, empty
otherwise). BOTH lanes get it, because `_fixer_prompt` is shared.

**TDD steps**
1. `test_launchers.py::test_a_freshness_class_repair_is_taught_the_pointer_policy` —
   `repair_class="skill_content_stale"` → the line is in the prompt;
   `repair_class="wording"` → it is not. Parametrized over both launch builders.
2. Run → **FAIL**. 3. Implement. 4. Re-run → **PASS**.
5. Commit: `feat(selfheal): fixers of fact-rot classes are taught the pointer policy (§4.7)`.

**Definition of done:** the class-conditional line is proven present and absent.

---

## T14 — Rule edits (door contract; OWN commits)

**Files:** `.claude/rules/selfheal.md` · `.claude/rules/timezone.md` ·
`tests/test_selfheal_guards.py` (extend).

The door contract for EVERY rule edit, in order (`.claude/rules/selfheal.md` §Doors +
`process.md`): harden marker → edit → green guard test the promise line can cite → a FRESH
zero-context wording reader subagent → journal row → its OWN commit.

**Step 1 — marker.** Before the first Edit:
```
mkdir -p others/harden
printf 'target: .claude/rules/selfheal.md\ndate: %s\ndocs-fetch: in-repo design %s\nform: prose — the shipped mechanics must read one way; the numbers they promise are pinned by tests/test_selfheal_guards.py\n' \
  "$(date +%F)" "docs/development/plans/2026-08-11-selfheal-engine-hardening-design.md" > others/harden/marker.md
```
(`require-harden-marker.sh` needs BOTH `docs-fetch:` and `form:` lines or the Edit is blocked.)

**Step 2 — the three `.claude/rules/selfheal.md` edits** (minimal DELTA edits; a full-file
rewrite is forbidden):
- **§The report** — the render set becomes ALL unreported rows, EVERY one of them rendered in
  full (id · artifact path · its one-line `result_summary` / `close_reason` / `revert_reason`),
  grouped by run, newest run first, then a final «earlier fixes (no run recorded)» group; then
  ONE `mark_report_shown` call. The rule must state plainly that nothing is collapsed into a
  counter — that is the owner's ruling of 2026-08-11 (C14), and a later session reading a
  70-line report must not «tidy» it. Keep the existing citation of
  `tests/tooling/selfheal/test_store.py::test_mark_report_shown_stamps_and_clears_atomically`
  (T9 extended that test and kept its name).
- **§Circuit breaker** — replace the interim owner-waiver sentence with the shipped rule: the
  ≥3-in-7-days leg is computed by `tooling/selfheal/retro.py::breaker_leg_b`; recurrences of
  `skill_content_stale` / `rot_ttl_expired` (the world moving) and of `rot_symbol_drift` (an
  unreliable recurrence signal) do NOT count; REVERTS always do.
- **New block «Reference freshness · probe tiers»** — the two doctrine sentences of §4.7.
- Do NOT touch the `## Doors` / `## Circuit breaker` heading text:
  `test_doors_table_matches_the_state_keys` slices the file between those exact anchors.

**Step 3 — guards** (staged in the SAME commit; this is what satisfies `rules-gate.sh` when a
promise word is added):
```python
def test_the_report_rule_promises_the_catch_up_set_in_full() -> None:
    """Owner ruling 2026-08-11 («Б»): the catch-up is rendered row by row.

    A later session meeting a 70-line report will be tempted to summarize it;
    the rule must forbid that in words, or the owner silently loses the
    outcomes this phase exists to hand him.
    """
    text = (_REPO_ROOT / ".claude/rules/selfheal.md").read_text(encoding="utf-8")
    assert "every unreported row" in text
    assert "never collapsed into a counter" in text
    assert "test_mark_report_shown_stamps_and_clears_atomically" in text


def test_breaker_leg_b_numbers_match_the_code() -> None:
    from tooling.selfheal.retro import (
        BREAKER_QUALITY_FAILURES_7D,
        FRESHNESS_ROT_CLASSES,
        RECURRENCE_UNRELIABLE_CLASSES,
    )

    text = (_REPO_ROOT / ".claude/rules/selfheal.md").read_text(encoding="utf-8")
    assert f"≥{BREAKER_QUALITY_FAILURES_7D}" in text
    for name in sorted(FRESHNESS_ROT_CLASSES | RECURRENCE_UNRELIABLE_CLASSES):
        assert name in text, f"the rule does not name the carve-out class {name}"


def test_the_freshness_doctrine_is_stated_and_matches_the_fixer_classes() -> None:
    from tooling.selfheal.engine.launchers import FRESHNESS_CLASSES

    text = (_REPO_ROOT / ".claude/rules/selfheal.md").read_text(encoding="utf-8")
    assert "Reference freshness" in text
    for name in sorted(FRESHNESS_CLASSES):
        assert name in text
```
(drift-locked BOTH ways: the rule cannot state a number the code does not hold.)

**Step 4 — `.claude/rules/timezone.md`**: extend the existing
«selfheal Saturday run TRIGGER» row (or add one directly beneath it) with the retry clause:
the deferral arms a TRANSIENT `systemd-run --on-calendar="<stamp> Europe/Kyiv"` timer for the
next 03:00 Kyiv, computed via `now_kyiv()`/`KYIV` from `libs/core/timezone.py` (never an
inline `ZoneInfo`), one per 48 h. This is the file's own «keep in sync» law — a timezone
change that does not touch it is an incomplete change. Adding a table row adds no absolute
promise, so `rules-gate.sh` passes; commit it together with the guard below:
```python
def test_the_timezone_registry_carries_the_selfheal_retry_clause() -> None:
    text = (_REPO_ROOT / ".claude/rules/timezone.md").read_text(encoding="utf-8")
    assert "systemd-run" in text and "Europe/Kyiv" in text
```

**Step 5 — the wording reader** (the ONE sanctioned subagent dispatch of this phase,
`process.md` EXCEPTIONS): dispatch a FRESH zero-context general-purpose agent, model
`sonnet`, description ending `[sonnet]`, whose whole prompt is: «Read
`.claude/rules/selfheal.md` §The report, §Circuit breaker and the «Reference freshness» block.
You have no context about this project. Name every sentence that could be read in more than
one way, and say the two readings. Do NOT edit anything.» The EDITING session fixes what it
names; the reader never edits.

**Step 6 — journal + commits.** `uv run python -m tooling.selfheal.journal --evidence "…"
--class rule_update --artifact .claude/rules/selfheal.md`. Then TWO commits, staged and
committed in separate Bash calls:
`docs(rules): selfheal.md — catch-up report, breaker leg B, freshness doctrine` and
`docs(rules): timezone.md — the selfheal deferral retry clause`.

**Definition of done:** both rule files read one way (reader's findings fixed), the three new
guards are green, `uv run pytest tests/test_selfheal_guards.py -q` passes, and each rule file
has its own commit with a journal row behind it.

**Risk / rollback:** a rules edit that contradicts the code. The drift-lock guards read the
numbers FROM the code, so the two cannot disagree silently. Rollback = revert the doc commit
(code is unaffected).

---

## T15 — Knowledge sync: the system spec

**Files:** `docs/system/tooling/selfheal.md` (via the harden-skill `spec-template.md`).

Read `.claude/skills/harden-skill/spec-template.md` IN FULL first and run its self-review gate
at the end (`process.md` knowledge-sync gate). Sections to update — nothing else:
1. `## The Saturday run, in order` (line ~189) — the front gates (doors → owner claim →
   preflight) BEFORE the works legs, and the deferral outcome.
2. A new subsection under it — deferral + the 48 h retry (naming `selfheal-retry-r<id>`).
3. `## The database — six tables` → `### runs` (line ~62) — the `heartbeat_at` / `pid`
   columns and the `deferred` status / `env` limit_hit.
4. A new paragraph on the startup janitor (what it reaps and what it never touches: trial
   BRANCHES).
5. `## The repair cycle (D20)` — the ready-queue scheduler replaces the batch wording; env
   deaths consume no attempt; attempt 2 carries the rejection reason.
6. `## Doors and the circuit breaker` (line ~119) — leg B beside the decoy leg, with its
   carve-outs.
7. `## For the owner` (line ~386) — the catch-up report semantics.
8. **The stale opening at line 12** — «Today the **doors are closed** …» is FALSE since
   2026-08-01 (live `state.doors = open`, `trial_runs_left = 0`); correct it, and fix the
   sample numbers line at ~391 so it no longer shows `doors=closed`.

Commit: `docs(system): selfheal spec — front gates, janitor, scheduler, leg B, catch-up`.

**Definition of done:** every mechanism this phase shipped is described where a zero-context
session would look for it, and the spec no longer states a door value the DB contradicts.

---

## T16 — Full verification + hand-off

1. `uv run pytest tests/` → the ONE canonical command; expect the full suite green
   (~6300 tests, ~30 s). Paste the summary line as evidence.
2. `/lint` — ruff + mypy over the changed files; fix everything. Confirm with numbers that no
   touched function crossed a cap (statements/branches per the forecasts in T4/T5).
3. `uv run pytest tests/tooling/dry/test_size_ratchets.py -q` — the noqa ratchet must be
   unchanged (the phase adds none).
4. Live sanity, read-only:
   `psql -d selfheal -tAc "SELECT count(*) FROM runs WHERE status='running' AND finished_at IS NULL"`
   (still 32 — the janitor reaps at the next real run, not from the test suite).
5. Update the hand-off (`dev-hand-off`) with `NEXT: Post-work`, update the backlog row, commit.

---

## 6. Spec-coverage map (design → task)

| Design | Requirement | Task(s) |
|---|---|---|
| §4.1 | preflight probe + launch builder + `run_claude` error text | T3 |
| §4.2 | cheap gates first · deferral row · systemd retry · manual never defers | T4 |
| §4.3 | `is_env_death` · tri-state attempt · per-row cap · run fuse · both lanes | T5, T6 |
| §4.4 | heartbeat columns + startup janitor (runs, worktrees, spills) | T1, T2 |
| §4.5 | catch-up stamp · `equip_repair` strip · rule text | T9, T14 |
| §4.6 | ready-queue scheduler · conflict set incl. grants · deletion completeness | T7 |
| §4.7 | doctrine riders: ruler block + fixer-prompt line | T13, T14 |
| §4.8 | leg B counter + carve-outs + close-out wiring + rule text | T10, T14 |
| §4.9 | `_CITATION` boundary + regression + row 550 + phantom sweep | T11, T12 |
| §4.10 | rejection reason into attempt 2, both lanes, in-run + cross-run | T8 |
| §4.11 | migration 007 + closed-set ripple (store, conductor, readers) | T1 |
| §4.12 | spec + rules + timezone sync | T14, T15 |
| §5 grill 1 | poisoned-row cap | T5 |
| §5 grill 5 | scheduler invariants pinned (merge lock, budget, worker slot) | T7 |
| §5 grill 10 | the scheduler's event-order test exists | T7 |

No orphan requirement; no orphan task (T16 is the verification gate, not a requirement).

---

## 7. Numbers to re-measure at Execute (they age)

| What | Query | Value at Plan (2026-08-11) |
|---|---|---|
| zombie `running` rows | `SELECT count(*) FROM runs WHERE status='running' AND finished_at IS NULL` | 32 |
| catch-up set | the T9 SQL's `WHERE` as a `SELECT count(*)` | 77 (44 with a run + 33 `fixed` without) |
| session-start counter | `SELECT count(*) FROM repairs WHERE status='fixed' AND meta->>'reported_at' IS NULL` | 71 |
| leg B reverts | `…status='reverted' AND updated_at > now()-interval '7 days'` | 0 |
| leg B countable recurrences | `…outcome='recurred' … AND repair_class NOT IN (3 carve-outs)` | 1 |
| malformed metas | `SELECT count(*) FROM repairs WHERE jsonb_typeof(meta) <> 'object'` | 5 |
| phantom drift rows | `…repair_class='rot_symbol_drift' AND status IN ('open','waiting')` | 3 (550, 551, 784) |

---

## Self-verify (gate — Plan)

- [x] CONSISTENCY: PASS — every design decision §4.1–§4.12 maps to a task in the §6 coverage
  map; terminology (`env death`, `deferred`, `leg B`, `conflict set`, `catch-up`) matches the
  design and the existing code's vocabulary.
- [x] SELF-CONSISTENCY: PASS — (a) each Global constraint is realized by a NAMED step: the
  1500-char cap by T8's `REJECTION_REASON_MAX` test, the 10-min janitor margin by T2's truth
  table, the 48 h retry window by T4's `may_schedule_retry` test, the frozen limits by
  touching `limits.py` in no task; (b) the one «copy this exactly» snippet that iterates a
  tracked set — T7's `run_ready_queue` contract — covers the FULL pending list including the
  drain path (`on_skipped` fires once with the exact remainder, pinned by its own test);
  (c) every hand-written count was re-derived from the prose beside it: the catch-up 77 =
  44 + 33 computed from the two live queries in §7, the leg-B 1 = 0 reverts + 1 countable
  recurrence, the four `batch_by_nonoverlap` sites counted from the grep output in C9.
- [x] COMPLETENESS: PASS — coverage map has no orphans; every new branch (defer / env death /
  cap / fuse / rate-limited / dead / malformed meta / manual run) has a task AND a named test.
- [x] GRANULARITY: PASS — 16 tasks, each independently testable and reviewer-rejectable, each
  with its own commit; no placeholders ("handle errors", "etc.") anywhere.
- [x] DEPENDENCY: PASS — topological order stated in §5; the only `[P]` marks are T2/T3
  (different files) and T9/T10 (different modules). T1 precedes every DB-touching task; T12
  follows T11 (its reason text cites T11's sha); T14 follows the tasks whose constants it
  drift-locks. No DI container exists in `tooling/` — the container-constructor hazard does
  not apply.
- [x] TESTABILITY: PASS — every task names its test file, its run command
  (`uv run pytest <path> -q`) and the expected FAIL→PASS transition.
- [x] CONTINUITY-WIRING: PASS — the two continuity predicates this phase introduces are
  tested against the REAL substrate: the retry-cap key against the real `state` table
  (T4, `selfheal_pool`), and the scheduler's ready predicate against a real `TaskGroup` with
  real `asyncio.Event` ordering (T7) — no mocked substrate stands in for either.
- [x] FRESH-EXECUTOR: PASS — every file path, symbol, SQL statement, shell command and
  expected value is written out; the only "read this first" pointers are the design §4 and
  the two templates T14/T15 require.
- [x] SAFETY: PASS — every task carries risk + rollback; the two irreversible ones are flagged:
  T12 (DB writes, verified statement by statement, no rollback) and T10's live precondition
  (STOP-and-report if the count is ≥3 at Execute).
- [x] RELOCATIONS: PASS — the phase moves/renames no file. The one DELETION
  (`batch_by_nonoverlap`) was grepped repo-wide and all FOUR sites have a task line (C9), with
  a re-grep required before T7's commit.
- [x] OBSERVABILITY: PASS — §2 enumerates the new events; every new path emits start/decision/
  complete with the `run_id` contextvar already bound by `_run_with_pool`; counts ride as
  kwargs (`reaped`, `worktrees`, `spills`, `count`, `repair_ids`).
- [x] ERROR-SURFACING: PASS — the conductor runs OUTSIDE the bot process and has no Telegram
  handler by design (its channel is the owner report + the run row). Every failure this phase
  can produce reaches the owner through a named mechanism: a deferral through
  `meta.deferred_reason` + the raised report flag (C6), a janitor failure through
  `logger.exception` + the run row, a breaker trip through `state.doors` reason text +
  `session-start.sh`. No silent branch: every guarded `except` logs.
- [x] GROUND-TRUTH: PASS — the §4 ledger is filled for all seven external surfaces, each with
  the probe that proved it (systemd-run run live, including the timezone trap C8); every
  internal fact a task depends on carries its file:line (`store.py:578-585`,
  `claude_proc.py:144`, `conductor.py:775-779`, `session-start.sh:14-15`,
  `claude_banners.py:97-115`, `timezone.py:12-18`, `repair_queue.py:306`,
  `test_properties.py:120-133`). No deferrals.
- [x] CROSS-REFS: PASS — after the final numbering, every `T<N>` and `C<N>` pointer in this
  document was re-read against its target: T1–T16 exist and are referenced in §5, §6 and the
  task bodies; C1–C13 exist and each is cited where it is applied.
- [x] RED-FIXTURES: PASS — the two non-trivial red claims were PROVEN at Plan: the citation
  regex (run live: `['.claude/approved-config.sh']` today → `[]` fixed, T11) and the shim's
  `error`-mode token shape (read from `conftest.py:161-167`, which is what makes C3 necessary).
  The catch-up (T9) and env-death (T5) reds are proven at code level with the exact lines that
  make them impossible today (`store.py:578-585`; `conductor.py:775-779` + `:683`). Every
  other new fixture targets a module that does not exist yet (ImportError — exempt).
- [x] PATH-PIN: PASS — every existing path cited was `ls`/read at Plan; the created ones are
  marked: `engine/preflight.py` (T3), `engine/janitor.py` (T2), `engine/scheduler.py` (T7),
  `db/migrations/007_engine_hardening.sql` (T1), `tests/tooling/selfheal/engine/test_preflight.py`
  (T3), `test_janitor.py` (T2), `test_scheduler.py` (T7).
- [x] BLAST-GREP: PASS — every changed symbol was grepped repo-wide: `_attempt_repair`
  (conductor only), `batch_by_nonoverlap` (4 sites, C9), `mark_report_shown` (store, checker
  text, rule citation, 1 test), `insert_run` (13 call sites → default-argument resolution C7),
  `RunRowStatus`/`LimitHit` (store + conductor), `_final_status`, `_process_repair`. Hardcoded
  inventories: `tests/tooling/selfheal/test_migrate.py` (extended by T1) and
  `test_model_sql_sync.py` (checked at T1 step 5). Ratchets: the file-length cap and the noqa
  ratchet both scan `apps` + `libs` only (`tooling/dry/common/paths.py:6` —
  `SCAN_ROOTS = ("apps", "libs")`), so `tooling/` is outside them; ruff still applies, which
  is why T4/T5 carry numeric statement/branch forecasts and two extractions
  (`_defer_run`, `_record_red`) instead of any suppression. Boundary guards: the
  started/completed pairing guard scans `apps`/`libs`/`scheduled_jobs.py` only
  (`tests/test_rule_guards_drift.py:199`), so the new engine events are unaffected — they are
  paired anyway by the §2 norm.
- [x] REUSE-CATALOG: PASS — §4 names all 13 `cards-*.md` shards read plus `SKILL.md` and the
  registry, the nearest components considered (`libs.llm.engine.claude_pool`,
  `libs.flows.topic_turns`) with the reason they are not reused, and what IS reused
  (`overlaps`, `merge_lock`, the worktree removers, `classify_error`, `now_kyiv`).
- [x] LINT-FORECAST: PASS — with NUMBERS. Measured today (AST count of statements/branches):
  `_run_workload` 31/4 → ~35/6; `_run_with_pool` 30/6 → ~36/8; `_process_repair` 14/4 →
  ~20/7; `_attempt_repair` 32/6 → ~38/8; `_verify_and_land` 29/9 → ~28/10 AFTER the
  `_record_red` extraction (without it: 33/11, one branch from the cap — which is why the
  extraction is written into T5, not left to Execute); `_run_repair_loop` 23/7 → ~20/5;
  home `_work_one` 13/5 → ~17/7. Caps: PLR0915 50, PLR0912 12, C901 10. New functions are
  written small (`_front_gates` ≈ 12/3, `_defer_run` ≈ 16/4, `run_ready_queue` ≈ 25/8,
  `run_janitor` ≈ 10/3). Every code block handed to Execute — including test helpers —
  carries typed signatures, and every embedded line is ≤88 columns.
