# System — obzvon-lock gate (potential → call_bot via libs Protocol)

Engine-only — no manager twin (the manager-facing behaviour lives in `docs/call/batch-list.md` §8 + `docs/call/tabs.md`). Source of truth: `potential/` + `call_bot/` code. Feature 2 of the `trainee-batch-and-list-fixes` phase.

## What it does

A trainee's **whole obzvon** is locked (all content buttons red, every tap toast-blocked) whenever **any** girl in her potential roster is **idle / overdue / fresh**, and unlocks the moment her roster is clean. The verdict reuses the existing potential track-state fold; the boolean is Redis-cached so the obzvon UI never folds on its critical path; a nightly Tashkent-midnight sweep re-renders so a roster that goes overdue at midnight turns red on its own.

## Cross-project boundary

The gate logic lives in `potential/` (it owns track-state folding) and is exposed to `call_bot` ONLY through the libs Protocol `ObzvonGateReader` (`libs/repositories/protocols.py`):
- `is_obzvon_locked(telegram_id) -> bool` — O(1) cached read for the render path (cold cache ⇒ `False`).
- `recompute(telegram_id) -> bool` — fold the roster, refresh the cache, return the new flag (obzvon-entry / pipeline-entry / nightly).

Implemented by `potential/services/obzvon_gate_service.py` `ObzvonGateService`; provided as `AnyOf[ObzvonGateService, ObzvonGateReader]` at REQUEST scope by `potential/providers/obzvon_gate.py` (auto-discovered). `call_bot` injects only `ObzvonGateReader` and never imports the gate implementation — drift-locked by `tests/potential/services/test_obzvon_gate_logging.py::test_call_bot_consumes_gate_only_via_libs_protocol`.

## Roster

A girl is in the gate roster iff she is a potential contact of THIS trainee: `assigned_to = trainee` AND `pipeline_added_at IS NOT NULL` AND `status IN ('hot','warm')`. This is exactly `ContactPotentialReader.get_page(telegram_id, filter_=None, offset=0, limit=10000)` — no new SQL. Events are batch-loaded via `EventBulkReader.get_batch_for_contacts` (one `= ANY(array)` query, no N+1). An empty roster ⇒ unlocked.

## Verdict — reuse, no new track logic

`potential/services/track_state/gate_verdict.py`:
- `compute_gate_verdict(row, today) -> "idle" | "overdue" | "fresh" | "clean"`:
  - `priority_group == NEW` (⟺ `is_fresh_cycle` and no active track) → `fresh`;
  - `priority_group == IDLE` (⟺ no active track, not fresh) → `idle`;
  - else (an active group), `min_open_action_days(row, today) < 0` → `overdue`;
  - else → `clean`. An action due **today** is still clean (days-to-event `0`, not `< 0`).
- `min_open_action_days(row, today)` = `min(track_days_to_event(row, t, today) for t in list_visible_tracks(row))`. Only reached for active rows, so `list_visible_tracks` is always non-empty there.

`compute_priority_group` (`priority.py`) gives NEW⟺fresh / IDLE⟺idle; `track_days_to_event` (`sort_key.py`, extracted to be shared with the filtered sort so the two never drift) gives per-track days-to-event. The verdict is author-agnostic — an open future-dated action by a DIFFERENT manager still makes the girl clean (`created_by` is logging-only). `ObzvonGateService._verdict_for` folds one contact via `build_candidate_row` (extracted into `track_state/fold.py`, reused by `ListPageService`) then calls `compute_gate_verdict`. The roster is locked iff any verdict ∈ `{idle, overdue, fresh}`; the service short-circuits on the first bad contact.

## Cache (cache-aside)

`potential/repositories/redis_obzvon_lock.py` `RedisObzvonLock` — key `call:obzvon_lock:{telegram_id}`, value `"1"`/`"0"`, TTL 2 days. `get` returns `bool | None` (`None` = cold cache). No `@stamina.retry` (local Docker Redis, per `error-handling.md §4`). Documented in `docs/call/system/redis-keys.md`.

- `is_obzvon_locked` reads the cached flag; `None` ⇒ `False` (edge j, cold cache unlocked).
- `recompute` folds the roster and writes the flag, then logs `obzvon_lock_recomputed` (`manager_id`, `locked`, `reason`, `roster_size`, `bad_contact_id`). On INFRA error (`ConnectionError | TimeoutError | OSError`) it is **fail-open** (edge i): keep the PREVIOUS cached flag, `logger.exception("obzvon_lock_recompute_failed")` (→ error topic), never crash the render. The except is NARROW so a genuine fold bug propagates (surfaced by the fire-and-forget done-callback / sweep per-trainee except), not swallowed.

## Recompute triggers (no per-event hook)

The cached flag is READ on every obzvon entry and REFRESHED at the same moment via `fire_and_forget_recompute(gate, telegram_id)` (`call_bot/features/trainee/gate_recompute.py`, strong-ref set + done-callback, drained in mock-server `_drain_all_renders`). So there is NO per-potential-event hook — the memo cannot be read stale because every obzvon entry self-heals it. Triggers:
- **Obzvon entry** — `/start` (`handle_cmd_start`), tab-switch-to-obzvon (`TabRenderCoordinator._render_obzvon`), back-to-list (`handle_on_back`).
- **Pipeline-entry** (a girl ENTERS the roster, edge m) — POST-COMMIT in `DispositionService._apply_pipeline_disposition` (call-flow `wants_program`/`thinking` → hot/warm) and `ContactFormService.create_contact_via_form` (Mini-App manual add). Fired after the transaction commits so the recompute reads the now-committed roster.
- **Nightly sweep** — see below.

## Nightly Tashkent-midnight sweep

`call_bot/services/lock_sweep.py` `run_lock_sweep(trainee_ids, gate, rerender)` — recompute every active trainee's lock and re-render their obzvon list; one trainee's failure is isolated (`try/except` + `logger.exception("obzvon_lock_sweep_trainee_failed")`, edge g). Emits `obzvon_lock_sweep_started` + `obzvon_lock_sweep_completed` (`trainees`, `locked_count`, `errors`) — flow drift-lock requires both (`test_obzvon_gate_logging.py`). Returns `SweepSummary`.

Driven by `main._lock_sweep_forever(app)` — a supervised loop mirroring `_set_webhook_forever`: `asyncio.sleep(_seconds_until_tashkent_midnight())` → `_run_lock_sweep_once(app)`; re-raises `CancelledError`, logs `obzvon_lock_sweep_loop_error` + backs off 60 s on other errors. Started after `dp.emit_startup` (`app.state.lock_sweep_task`, done-callback `_on_sweep_task_done`), cancelled in shutdown. `_run_lock_sweep_once` opens a request-scope container, resolves `ObzvonGateReader` + `ManagerRoleReader` + `Bot` + `RedisTraineeSession` + `RedisCallState` + `Settings`, lists active `TRAINEE` managers, and re-renders each via `render_batch_list(..., locked=)`. The per-trainee `rerender` is a **no-op** unless the trainee has a `main_msg_id`, is on the obzvon tab (`active_tab == "obzvon"`), and is on the list (`current_contact_id is None`) — so it never clobbers a card or another tab.

## UI lock (call_bot side)

See `docs/call/system/batch-list.md` §"Obzvon-lock gate" for the `locked` render flag (forces `danger`, F1 colour overridden, icons unchanged) and the per-action toast-block (`on_contact` / `on_call` / `add_contact` / `next_batch`; tab row deliberately unguarded). Toast: `BatchListTemplates.obzvon_locked()` (`🔒 Сначала назначь действия в Потенциальных` / `🔒 Avval Potensiallarda harakatlarni tayinlang`).

## Events

| Event | Where | Fields |
|---|---|---|
| `obzvon_lock_recomputed` | `ObzvonGateService.recompute` (success) | `manager_id`, `locked`, `reason`, `roster_size`, `bad_contact_id` |
| `obzvon_lock_recompute_failed` | `ObzvonGateService.recompute` (infra fail-open) | `manager_id` |
| `obzvon_lock_blocked` | obzvon action handlers when locked | `telegram_id`, `surface` |
| `obzvon_lock_sweep_started` / `obzvon_lock_sweep_completed` | `run_lock_sweep` | `trainees` (+ `locked_count`, `errors` on complete) |
| `obzvon_lock_sweep_trainee_failed` | `run_lock_sweep` per-trainee except | `manager_id` |
| `obzvon_lock_recompute_task_failed` | `gate_recompute` done-callback | (exc_info) |
| `obzvon_lock_sweep_loop_error` | `main._lock_sweep_forever` | (exc_info) |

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
