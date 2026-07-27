# System — obzvon-lock gate (potential → call_bot via libs Protocol)

Engine-only — no manager twin (the manager-facing behaviour lives in `ai/surfaces/qa-assistant/call/skills/call-batch-list/SKILL.md` §8 + `ai/surfaces/qa-assistant/call/skills/call-tabs/SKILL.md`). Source of truth: `potential/` + `call_bot/` code. Feature 2 of the `trainee-batch-and-list-fixes` phase.

## What it does

A trainee's **whole obzvon** is locked (all content buttons red, every tap toast-blocked) whenever **any** girl in her potential roster is **idle / overdue / fresh**, and unlocks the moment her roster is clean. The verdict reuses the existing potential track-state fold; the boolean is Redis-cached so the obzvon UI never folds on its critical path. **Yesterday-grace:** `fresh` / `idle` lock only from the **next Tashkent day** — a girl whose problem arose **today** is graced (clean) until midnight; `overdue` is due-date-driven and is unaffected. The entry recompute **re-renders the list the instant the lock flips** (red↔blue), and a nightly Tashkent-midnight sweep (APScheduler) re-renders so a roster that goes overdue / out of grace at midnight turns red on its own.

## Cross-project boundary

The gate logic lives in `potential/` (it owns track-state folding) and is exposed to `call_bot` ONLY through the libs Protocol `ObzvonGateReader` (`libs/repositories/protocols.py`):
- `is_obzvon_locked(telegram_id) -> bool` — O(1) cached read for the render path (cold cache ⇒ `False`).
- `recompute(telegram_id) -> bool` — fold the roster, refresh the cache, return the new flag (obzvon-entry / pipeline-entry / nightly).

Implemented by `potential/services/obzvon_gate_service.py` `ObzvonGateService`; provided as `AnyOf[ObzvonGateService, ObzvonGateReader]` at REQUEST scope by `potential/providers/obzvon_gate.py` (auto-discovered). `call_bot` injects only `ObzvonGateReader` and never imports the gate implementation — drift-locked by `tests/apps/potential/services/test_obzvon_gate_logging.py::test_call_bot_consumes_gate_only_via_libs_protocol`.

## Roster

A girl is in the gate roster iff she is a potential contact of THIS trainee: `assigned_to = trainee` AND `pipeline_added_at IS NOT NULL` AND `status IN ('hot','warm')`. This is exactly `ContactPotentialReader.get_page(telegram_id, filter_=None, offset=0, limit=10000)` — no new SQL. Events are batch-loaded via `EventBulkReader.get_batch_for_contacts` (one `= ANY(array)` query, no N+1). An empty roster ⇒ unlocked.

## Verdict — reuse, no new track logic

`potential/services/track_state/gate_verdict.py`:
- `compute_gate_verdict(row, today, entered_state_on) -> "idle" | "overdue" | "fresh" | "clean"`:
  - `priority_group == NEW` (⟺ `is_fresh_cycle` and no active track) → `fresh` **iff `entered_state_on < today`**, else `clean` (yesterday-grace);
  - `priority_group == IDLE` (⟺ no active track, not fresh) → `idle` **iff `entered_state_on < today`**, else `clean` (yesterday-grace);
  - else (an active group), `min_open_action_days(row, today) < 0` → `overdue`;
  - else → `clean`. An action due **today** is still clean (days-to-event `0`, not `< 0`).
- `min_open_action_days(row, today)` = `min(track_days_to_event(row, t, today) for t in list_visible_tracks(row))`. Only reached for active rows, so `list_visible_tracks` is always non-empty there.

**Grace signal — `entered_state_on`.** `ObzvonGateService._verdict_for` computes it as the **Tashkent date of `max(created_at)`** over the girl's already-loaded events (`.astimezone(TASHKENT).date()`; defensive `default=None` → `today`, so a girl with no history collapses `fresh`/`idle` to `clean` and can never lock). It is the latest-event date, NOT `pipeline_added_at`: a `reassign` writes a today-dated `CONTACT_REASSIGNED` event but does **not** re-stamp `pipeline_added_at`, so keying off the column would falsely red a reassigned girl. The latest-event date is correct for every entry path (add / re-add / reassign / action-close). `overdue` ignores `entered_state_on` entirely (a track due strictly before today is by definition from yesterday or earlier). `business_today()` (Tashkent) is `today`.

`compute_priority_group` (`priority.py`) gives NEW⟺fresh / IDLE⟺idle; `track_days_to_event` (`sort_key.py`, extracted to be shared with the filtered sort so the two never drift) gives per-track days-to-event. The verdict is author-agnostic — an open future-dated action by a DIFFERENT manager still makes the girl clean (`created_by` is logging-only). `ObzvonGateService._verdict_for` folds one contact via `build_candidate_row` (extracted into `track_state/fold.py`, reused by `ListPageService`) then calls `compute_gate_verdict`, returning `(verdict, entered_state_on)`. The roster is locked iff any verdict ∈ `{idle, overdue, fresh}`; the service short-circuits on the first bad contact and logs its `entered_state_on`.

## Cache (cache-aside)

`potential/repositories/redis_obzvon_lock.py` `RedisObzvonLock` — key `call:obzvon_lock:{telegram_id}`, value `"1"`/`"0"`, TTL 2 days. `get` returns `bool | None` (`None` = cold cache). No `@stamina.retry` (local Docker Redis, per `error-handling.md §4`). Documented in `docs/system/apps/call/redis-keys.md`.

- `is_obzvon_locked` reads the cached flag; `None` ⇒ `False` (edge j, cold cache unlocked).
- `recompute` folds the roster and writes the flag, then logs `obzvon_lock_recomputed` (`manager_id`, `locked`, `reason`, `roster_size`, `bad_contact_id`, `entered_state_on` — the locking girl's grace date, ISO or null). On INFRA error (`ConnectionError | TimeoutError | OSError`) it is **fail-open** (edge i): keep the PREVIOUS cached flag, `logger.exception("obzvon_lock_recompute_failed")` (→ error topic), never crash the render. The except is NARROW so a genuine fold bug propagates (surfaced by the fire-and-forget done-callback / sweep per-trainee except), not swallowed.

## Recompute triggers (no per-event hook)

The cached flag is READ on every obzvon entry and REFRESHED at the same moment via `fire_and_forget_recompute(gate, telegram_id, rerender=None)` (`call_bot/features/trainee/gate_recompute.py`, strong-ref set + done-callback, drained in mock-server `_drain_all_renders`). So there is NO per-potential-event hook — the memo cannot be read stale because every obzvon entry self-heals it. Triggers:
- **Obzvon entry (re-renders on flip)** — `/start` (`handle_cmd_start`), tab-switch-to-obzvon (`TabRenderCoordinator.switch_tab` obzvon branch, fired AFTER the entry render so the rerender guard reads the post-render session), back-to-list (`handle_on_back`). Each builds a `rerender` closure via `make_obzvon_rerender(bot, session, call_state, settings)` and passes it, so `fire_and_forget_recompute` runs the shared `lock_sweep.recompute_and_rerender(tid, gate, rerender)`: read the previous cached flag, recompute, and re-render the list **only when `new != previous`** (a flip repaints red↔blue within ~1s; an unchanged flag never edits the message → no "message is not modified"). The rerender is guarded by `obzvon_list_rerender_target` (renders only on the obzvon LIST with a live main message — never clobbers a card / another tab).
- **Pipeline-entry** (a girl ENTERS the roster, edge m) — POST-COMMIT in `DispositionService._apply_pipeline_disposition` (call-flow `wants_program`/`thinking` → hot/warm) and `ContactFormService.create_contact_via_form` (Mini-App manual add). These pass `rerender=None` (no render deps in that context) → recompute only; the flip repaints on the trainee's next obzvon entry.
- **Nightly sweep** — see below.

## Nightly Tashkent-midnight sweep

`call_bot/services/lock_sweep.py` `run_lock_sweep(trainee_ids, gate, rerender)` — recompute every active trainee's lock and re-render their obzvon list on a flip; one trainee's failure is isolated (`try/except` + `logger.exception("obzvon_lock_sweep_trainee_failed")`, edge g). Its loop body delegates to the SAME `recompute_and_rerender` the entry paths use (flip-only re-render — previous≠new ⇒ render), so sweep and entry share one path. Emits `obzvon_lock_sweep_started` + `obzvon_lock_sweep_completed` (`trainees`, `locked_count`, `errors`) — flow drift-lock requires both (`test_obzvon_gate_logging.py`). Returns `SweepSummary`. The shared `rerender` closure (`make_obzvon_rerender`) is a **no-op** unless the trainee has a `main_msg_id`, is on the obzvon tab (`active_tab == "obzvon"`), and is on the list (`current_contact_id is None`) — so it never clobbers a card or another tab.

**Scheduler — APScheduler engine + root registry.** The nightly run is now an APScheduler job, not a hand-rolled `asyncio.sleep` loop. Three layers:
- **Engine** `libs/scheduler/scheduler.py` (project-agnostic, imports no feature project): `ScheduledJob` (frozen dataclass — `id`, `func`, `trigger`, `args`, `misfire_grace_time=3600`, `coalesce=True`, `max_instances=1`), `create_scheduler()` → `AsyncIOScheduler(timezone=TASHKENT)` with an `EVENT_JOB_ERROR` listener (`_log_job_error` → `scheduled_job_failed`, since APScheduler swallows job exceptions by default), and `register(scheduler, jobs)`.
- **Registry** `scheduled_jobs.py` (repo root — composition root, may import any project): `all_jobs(app)` returns the `ScheduledJob` list. The obzvon job is `id="obzvon-lock-sweep"`, `CronTrigger(hour=0, minute=1, timezone=TASHKENT)` (00:01 Tashkent — one minute past midnight so the date has rolled over), `args=(app,)`, `func=_run_lock_sweep_once` (moved here from `main.py`). `_run_lock_sweep_once` opens a request-scope container, resolves `ObzvonGateReader` + `ManagerRoleReader` + `Bot` + `RedisTraineeSession` + `RedisCallState` + `Settings`, lists active `TRAINEE` managers, builds the shared `rerender` via `make_obzvon_rerender`, and calls `run_lock_sweep`.
- **Lifespan** (`main.py`): after `dp.emit_startup`, `create_scheduler()` → `register(scheduler, all_jobs(app))` → `scheduler.start()`, stashed on `app.state.scheduler`; shutdown does `scheduler.shutdown(wait=False)` in its own try/except. `misfire_grace_time=3600` + `coalesce=True` ⇒ a process busy/restarting across 00:01 still fires once within the hour; `max_instances=1` ⇒ no overlap. Single process / single worker ⇒ exactly one scheduler. A restart spanning midnight is also covered by the on-entry recompute (the other safety net). Drift-lock: `tests/test_scheduled_jobs.py` asserts the job runs at `hour=0, minute=1, Asia/Tashkent`; engine unit tests in `tests/libs/scheduler/test_scheduler.py`.

## UI lock (call_bot side)

See `docs/system/apps/call/batch-list.md` §"Obzvon-lock gate" for the `locked` render flag (forces `danger`, F1 colour overridden, number/badge unchanged) and the per-action toast-block (`on_contact` / `on_call` / `add_contact` / `next_batch`; tab row deliberately unguarded). Toast: `BatchListTemplates.obzvon_locked()` (`⚠️ В Потенциальных есть девушки без задачи. Назначь действие — и обзвон разблокируется` / `⚠️ Potensiallarda vazifasiz qizlar bor. Harakat tayinlang — qo'ng'iroq ochiladi`).

## Events

| Event | Where | Fields |
|---|---|---|
| `obzvon_lock_recomputed` | `ObzvonGateService.recompute` (success) | `manager_id`, `locked`, `reason`, `roster_size`, `bad_contact_id`, `entered_state_on` |
| `obzvon_lock_recompute_failed` | `ObzvonGateService.recompute` (infra fail-open) | `manager_id` |
| `obzvon_lock_blocked` | obzvon action handlers when locked | `telegram_id`, `surface` |
| `obzvon_lock_sweep_started` / `obzvon_lock_sweep_completed` | `run_lock_sweep` | `trainees` (+ `locked_count`, `errors` on complete) |
| `obzvon_lock_sweep_trainee_failed` | `run_lock_sweep` per-trainee except | `manager_id` |
| `obzvon_lock_recompute_task_failed` | `gate_recompute` done-callback | (exc_info) |
| `scheduled_job_failed` | scheduler `EVENT_JOB_ERROR` listener (`libs/scheduler`) | `job_id`, (exc_info) |

Behaviour capture (button press + popup) is inherited from `BehaviourLogMiddleware`; handlers emit only these business events.

## Tests

- Verdict: `tests/potential/services/track_state/test_gate_verdict.py`, `test_track_days_to_event.py`.
- Service: `tests/potential/services/test_obzvon_gate_service.py` (any-bad-locks / all-clean / empty / cold-cache / fail-open).
- Cache: `tests/potential/repositories/test_redis_obzvon_lock.py`.
- Provider: `tests/potential/providers/test_obzvon_gate_provider.py`.
- Render + UI: `tests/call_bot/features/trainee/test_render_batch_locked.py`, `handlers/test_obzvon_entry_locked.py`, `handlers/test_obzvon_lock_block.py`, `test_gate_recompute.py`.
- Pipeline-entry recompute: `tests/call_bot/services/test_disposition_service.py`.
- Sweep: `tests/call_bot/test_lock_sweep.py`.
- Drift-locks: `tests/potential/services/test_obzvon_gate_logging.py` (events + gate boundary).
