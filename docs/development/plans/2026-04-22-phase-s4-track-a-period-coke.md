# Phase S4 — Track A: Period + Coke Cycle — Implementation Plan

> **For agentic workers:** Per project rule 3.1.4 (no subagents for plan writing or execution). Read the full plan and execute inline in the main context, step-by-step. Steps use checkbox (`- [ ]`) syntax for tracking. After every task: `pytest tests/call_bot/ tests/libs/ tests/potential/` and commit.

**Goal:** Trainees can run the full Track A cycle (`⏳ Месячные → 💊 Коки → ✅ Готово / ❌ Отмена / ❌ Перестала пить / 📅 Перенести`) end-to-end. Main card Track A line renders all 8 spec states (`main-card.md §"Все состояния трека А"`); two new sub-cards (`Ждём месячные`, `Пьёт коки`) wire 5 buttons each. Three `DatePickerFlow` instances + two `TextInputWithLLMFlow` instances bolt to the S3 constructors via thin per-flow configs. `compute_track_a` is upgraded from the S2 `EMPTY`-only stub into a full event-fold returning `WAITING_PERIOD / COKE_ACTIVE / CLOSED_SUCCESS / CLOSED_NEGATIVE` with all rendering data attached.

**Architecture:** Pure-function event sourcing — `compute_track_a(events, *, now) -> PeriodTrackState` folds the contact's event log left-to-right (chronological, the order `CandidateEventsRepository.get_for_contact` returns) and returns a frozen dataclass that carries every field the renderer or the next handler needs (active event ids for `previous_event_id` chains, dates, day counters, extension counter, closed reason). Sub-cards are just two more `_build_mode_body` shapes; we extend `render/main_card.py` to dispatch by `track_a.kind` and add `render/sub_period.py` + `render/sub_coke.py` peer modules. Sub-card buttons fire a single new `PeriodSubAction(CallbackData)` class — its handlers either re-render (the `[◀ Назад]` back button) or kick off a flow (`DatePickerFlow` / `TextInputWithLLMFlow` constructor instances). Each flow instance is built once at module load via `create_*_router(config, ...)` and routed under the existing `potential_pipeline` parent router.

**Layer contract (explicit):**
- `potential/services/track_state/period.py` — pure function only. Imports `datetime`, `potential.models.*`. NO side effects, no async, no I/O, no Telegram, no Redis.
- `potential/features/potential_pipeline/render/sub_period.py`, `render/sub_coke.py` — presentation layer. Imports `aiogram`, `libs.telegram.edit_message`, `libs.i18n`, templates. NO DB, NO Telegram-side-effecting calls except `edit_message`.
- `potential/features/potential_pipeline/handlers/track_a/*.py` — thin handler files (≤5 DI deps each). Read `contact_id` from FSM state data, fetch `PotentialCardData` via `CardFetcher`, call `EventWriter` / repo methods, then `fire_and_forget_card_render` or fire sub-card render. NO business rules.
- Track A "save" callbacks (`on_selected` / `on_save` passed to S3 constructors) live in dedicated `potential/services/period_service.py` — single class `PeriodService` orchestrating event append + card refresh. The handler module wires the closure; the service knows nothing about Telegram beyond receiving `bot, telegram_id, thread_id, entry_msg_id` from the constructor.

**Tech Stack:** Python 3.13+, aiogram 3.27+, `aiogram-calendar>=0.6.0,<0.8.0` (already in `pyproject.toml` from S3), `asyncpg` Pool with the existing `CandidateEventsRepository.append() / append_many() / complete_and_schedule()` methods (no repo additions), `RedisStorage` 7-day TTL FSM (S1b), `events_isolation` Dispatcher serialization (S1b), `pytest-asyncio` + `hypothesis` + `MockTelegramBot` for tests. The `LLMNormalizer` Protocol (S3) is reused unchanged.

**Design pattern decisions (skill alignment):**
- **`compute_track_a` = pure function event-fold** (`python-design-patterns` Pattern 2 — Enum + match dispatch over State pattern; "Start with functions" rule). No class wrapper, no Protocol — direct import. Pure, deterministic, trivially testable.
- **Closure-based Strategy** (`python-design-patterns` Pattern 1 §A) for `_make_on_selected` / `_make_cancel_to` / `_make_on_save` — the constructor configures behaviour via closure, no Strategy class.
- **6 single-method Protocols on `PeriodService`** — the skill's default ("Functions for single-method") is **overridden by project rule `.claude/rules/architecture.md §11` — ISP Protocols by use-case** (`<Entity><Action>` naming). Per `using-superpowers` instruction priority, project rules win. The 6 Protocols (`PeriodWaitingSaver`, `CokeStartTransition`, `PeriodReschedule`, `PeriodCanceller`, `CokeFinisher`, `CokeStopper`) all resolve to the same `PeriodService` instance via Dishka `AnyOf`, so handlers see only the slice they need. Same pattern as `ContactProvider` in S2.
- **`PeriodService` size — 6 methods, single dependency (`EventWriter`).** At the edge of `.claude/rules/patterns.md §9` "No God classes (7+ methods or 3+ responsibilities)". Justified: single domain (Track A), single responsibility (event payload construction + write), zero shared mutable state. If S5/S6 grow Track B/C past 4 methods we keep them in `AnalysisService` / `OtherService` — never collapse into one mega-service.
- **No Adapter pattern additions** — `DatePickerFlow` / `TextInputWithLLMFlow` stay as the S3-built adapters around `aiogram_calendar`; we extend their contract (Tasks 3, 9.1.5) rather than wrap them.
- **No Decorator additions** — `@stamina.retry` already wraps the LLM call (S3); no new retry decorators in S4 (DB writes are short transactions, asyncpg Pool reconnect handles transient failures per `.claude/rules/database.md §4`).
- **No State class** — even though Track A maps onto a state machine, the canonical Python translation per the skill is "Enum + dict dispatch" + match in `compute_track_a`. The `TrackStateKind` enum + match fold delivers the same guarantees without a class hierarchy.

**Performance decisions (skill alignment — `python-performance`):**
- `_TRACK_A_SCHEDULED_KINDS = frozenset({...})` and `_TRACK_A_REASON_CODES = frozenset({...})` — module-level frozenset for O(1) membership in `_is_track_a` (skill anti-pattern §1).
- `waiting_chain_ids` / `coke_chain_ids` — `set[int]` inside the fold for O(1) `previous_event_id in chain` checks; max ~10 items, mutation needed so plain set (not frozenset).
- `PeriodTrackState`, `PeriodService`, all template classes use `dataclass(frozen=True, slots=True)` — 56B per instance (vs 344B regular class).
- `compute_track_a` returns immutable dataclasses, exposes pure-function event fold — no allocation per render call beyond the `PeriodTrackState` itself + match arms.
- `_pending_sub_period_renders`, `_pending_sub_coke_renders` — `set[asyncio.Task]` for O(1) discard via `add_done_callback` (skill §async, mirrors S2 `_pending_card_renders`).
- `from datetime import timedelta` MUST live at module top in `track_a_line.py` and `period.py`, never inside hot-path functions (skill anti-pattern §6 — local-variable lookup beats LOAD_GLOBAL+LOAD_ATTR).
- All renders use `"\n".join([...])` or single f-strings — never `+=` in loops (skill anti-pattern §2).
- `card_fetcher.fetch_card` runs an internal `asyncio.TaskGroup` (S2) for contact+phones+events in parallel — already optimal.
- **Optional future optimization (NOT in S4 scope):** each Track A save handler does `fetch_card → service.write → fetch_card` (~2× ~50ms TaskGroup latency). The first `fetch_card` could be eliminated by passing `waiting_event_id` / `coke_event_id` via FSM data on dispatcher entry; subsequent save reads from FSM. Trade-off: stale-data risk if user idles for hours then clicks save. `events_isolation` (S1b) + 7-day FSM TTL bound the race — but until we measure ≥1000 Track A clicks/day per trainee, the extra 50ms is well under user perception. Note in `PROGRESS.md` as a defer-able win.

**Postgres decisions (skill alignment — `postgres-patterns`):**
- **No new migrations.** S1b shipped `candidate_events` + `contacts.pipeline_added_at` + indexes (`idx_events_contact_created_desc`, `idx_events_type`, `idx_contacts_pipeline_active`). Track A reads/writes use the existing schema and indexes — no new files in `db/migrations/potential/`.
- **All writes use `$1, $2` parameters** through the existing `CandidateEventsRepository.append() / complete_and_schedule()` methods. `PeriodService` constructs Python `dict` payloads only; `asyncpg` handles JSON encoding via the `_init_connection` JSONB codec registered in `libs/providers/infra.py` (S1b, `.claude/rules/database.md §24`).
- **Short transactions, external calls outside.** `complete_and_schedule` (the only multi-write Track A path) is pure-SQL inside `async with conn.transaction()` — no LLM call, no Telegram call, no Redis call. The LLM call (`TextInputWithLLMFlow`) finishes BEFORE `on_save` fires; the Telegram render is `fire_and_forget_card_render` AFTER the write.
- **Indexes cover every Track A query path.** `get_for_contact(contact_id)` uses `idx_events_contact_created_desc (contact_id, created_at DESC)`. `get_batch_for_contacts(contact_ids[])` uses `WHERE contact_id = ANY($1::bigint[])` which the same index serves (leftmost prefix). `EventType`-filtered queries (S7 filter counts) use `idx_events_type`.
- **No N+1 in handlers.** `card_fetcher.fetch_card` already runs `asyncio.TaskGroup` (S2) for contact + phones + events in parallel — single round-trip per source. `PeriodService` writes 1 event per call (or 2 via `complete_and_schedule` transaction) — never inside a loop.
- **No `@stamina.retry` on Track A writes.** `.claude/rules/database.md §4` rule: local asyncpg Pool handles reconnection; we do NOT decorate repo methods with stamina. (Stamina IS already on the LLM call from S3 — different layer, different concern.)
- **Specific exception handling at the boundary.** `CandidateEventsRepository.append` already lets `asyncpg.ForeignKeyViolationError` propagate (S1b code: "Fail fast — programmer bug in caller"). For Track A, the realistic FK race is "trainee clicks save on a contact that was just archived by another concurrent action" — the FK CASCADE on `contact_archived → move_to_trash` deletes the contact, then our INSERT fails with FK violation. Mitigation: noted as **PM-S4-5** below; no extra try/except around the service call (let `TelegramErrorMiddleware` log it; user sees nothing — the next refresh shows the new state).
- **No SKIP LOCKED, advisory locks, or VACUUM tuning** — append-only event log on a small table; serialized via `events_isolation` per FSM key.
- **All payload keys are snake_case** (`expected_date`, `start_date`, `previous_event_id`, `reason_code`, `reason_ru`, `reason_uz`, `original_lang`, `normalized_by_llm`) — matches `db-schema.md` and existing `EventType` enum values.

**Layered-architecture decisions (skill alignment — `python-layered-architecture`):**
- **Pure layered (default)** — Handler (`features/potential_pipeline/handlers/track_a/*`) → Service (`PeriodService`) → Repository (`CandidateEventsRepository` via `EventWriter` Protocol). Dependencies always flow downward.
- **Layer return types per skill table:** Service writes return `int` (event id, primitive); the `compute_track_a` pure function returns `PeriodTrackState` (frozen dataclass); repos return `int` (id) or `list[CandidateEvent]` (Pydantic model). All match the skill's "Layer Contracts" table.
- **Handlers stay thin** — `handle_period_entry` does dispatch (read `track_a.kind`, call one of three render/picker entries) — this is presentation routing, not business logic. Sub-card single-event handlers (`handle_finish_coke`) follow the pattern `parse → fetch → call service → render`.
- **`Bot` lives only in handler-module closures** — `_make_on_save(bot=..., canceller=..., card_fetcher=...)` captures `bot` lexically inside `handlers/track_a/period_cancel_flow.py::build_router(...)`. The captured `bot` never crosses into `PeriodService` — service methods take primitives only (`int, date, str, bool`).
- **Protocol placement override** — the skill says "Protocols live with the consumer". The project convention (S2/S3 baseline: `LLMNormalizer`, `ListPageFetcher`, `CardFetcher` all in `potential/services/protocols.py`) places them with the implementer. We follow project convention for symmetry with existing code; both placements are defensible.
- **No service-to-service calls in service layer** — `PeriodService` depends only on `EventWriter`. Cross-aggregate composition happens in handlers (which compose `CardFetcher` + `PeriodService`). This satisfies the skill's "Service A never calls Service B directly" rule.
- **No business rule check "trainee owns contact" inside `PeriodService`.** Authorization is enforced by FSM-per-user key isolation (aiogram FSM key includes `user_id`) plus `PotListOpen`'s `assigned_to == telegram_id` gate (S2). The `created_by` field on every event is the trainee's `telegram_id` — this preserves the audit trail even if reassignment races (rare). The service stays free of access logic; that lives in middleware + dispatcher list filter.
- **Validation placement:**
  - Input format: not applicable — no free-text inputs at the service boundary; the LLM flow normalizes inputs upstream.
  - Data shape: `CandidateEvent` is a frozen Pydantic model; payload dict is validated by the existing `CandidateEventsRepository.append` contract.
  - Business rules: `compute_track_a` enforces "ACTION_EXTENDED only counts if `previous_event_id ∈ waiting_chain_ids`" (the chain-aware fold). No "rule engine" needed.
  - DB constraints: FK violations bubble to the middleware (PM-S4-5).

**Idiomatic-Python decisions (skill alignment — `python-idioms`):**
- **Guard clauses, max 2 nesting levels** — every dispatcher / sub-card handler uses early-return for missing FSM data, missing chain-anchor ids, missing msg_id (S2 already follows this pattern).
- **EAFP via `.get()`** for event payload reads (`p.get("kind")`, `p.get("previous_event_id")`, `p.get("reason_code")`) — payload is `dict[str, Any]` from JSONB, missing keys must not raise (event types vary).
- **No bare `except`** — all flow constructors and handlers catch named exceptions only (`TelegramAPIError`, `ContactNotFoundError`, `asyncpg.PostgresError`).
- **f-strings everywhere** — no `.format()` or `%` formatting.
- **No mutable defaults** — `PeriodTrackState` defaults are all immutable (`None`, `0`, `""`, `TrackStateKind.EMPTY`); no `[]` or `{}` defaults.
- **`coke_start is not None`, not `if coke_start`** — Track A code MUST use explicit `is not None` checks for `date | None` fields (skill rule §1/§7). Reason: if a future refactor ever changes the field to `int | None`, falsy-check would silently treat `0` as "absent". Apply throughout `period.py` and `track_a_line.py` — replace any `if coke_start:` / `if expected:` / `if closed_at:` with `if coke_start is not None:` etc.
- **`copy.replace()` for post-fold updates (Python 3.13+)** — instead of full reconstruction:
  ```python
  # OLD:
  state = PeriodTrackState(
      kind=state.kind, expected=state.expected,
      overdue_days=overdue, extension_count=state.extension_count,
      waiting_event_id=state.waiting_event_id,
  )

  # NEW (Python 3.13+):
  from copy import replace
  state = replace(state, overdue_days=overdue)
  ```
  Apply in `compute_track_a`'s post-fold branch where we fill `overdue_days` / `coke_day`. Same semantics, much less noise.
- **`match` over if-chain** in `compute_track_a` event-fold dispatch (already in plan code) — Python 3.10+ structural matching for ACTION_SCHEDULED / EXTENDED / COMPLETED / CANCELLED. The `match e.event_type:` pattern is the canonical Python 3 way to dispatch over a closed enum.
- **Comprehension over append-loop** — `track_events = [e for e in events if _is_track_a(e)]` is one line, materialized for the empty-check guard + single-pass fold. No generator here because we need `if not track_events:` truthiness check.
- **`type` statement (PEP 695)** for type aliases inside `track_a_line.py` if needed (`type DateOrNone = date | None`). None needed in current code; note for future.
- **Anti-idiom scan clean** — no `type(x) ==`, no `except:`, no `if x == True`, no `range(len(...))`, no `for k in d.keys():`, no `sum([list comp])`, no `hasattr` (use `getattr(..., default)`), no `from x import *`, no `is 42`.

**Async-pattern decisions (skill alignment — `async-python-patterns`):**
- **Fire-and-forget via canonical pattern.** Each new render module (`sub_period.py`, `sub_coke.py`) keeps a module-level `_pending_*_renders: set[asyncio.Task]` + `add_done_callback(_pending.discard)` — exactly the canonical pattern from skill §"No Fire-and-Forget Tasks". Without this, Python 3.12+ event loop's weak references would garbage-collect mid-render.
- **Named tasks** — `name=f"pot-sub-period-{telegram_id}-{contact.id}"` and `pot-sub-coke-{telegram_id}-{contact.id}` so `asyncio.all_tasks()` is useful during incidents.
- **No new `TaskGroup` blocks.** `card_fetcher.fetch_card` (S2) is the only TaskGroup we touch — through `CardFetcher`, no behaviour change. Sequential `fetch → save → fetch` in handlers IS sequential by design (the second fetch depends on the save's effect).
- **`drain_pending_*_renders` helpers added but NOT wired into lifespan shutdown** — this matches the S2 baseline pattern. `drain_pending_card_renders` and `drain_pending_list_renders` from S2 also exist but aren't called on shutdown. Accepted: Telegram edits are idempotent; at most the last in-flight render is lost on shutdown — next user click re-renders. If we ever decide to wire them, do it once for all `_pending_*` sets in `main.py` lifespan shutdown — out of scope for S4.
- **No new timeouts in S4.** `asyncpg.Pool` carries `command_timeout=60` from S1b; LLM is wrapped in `stamina.retry_context` (S3). Telegram `edit_message` relies on aiohttp default + S3's `topic-dead` recovery. No new `asyncio.timeout()` blocks needed.
- **No new sync primitives.** `events_isolation` on the Dispatcher (S1b) serializes parallel clicks per FSM key — no `asyncio.Lock` needed at handler level. LLM `asyncio.Semaphore(5)` (S3) untouched.
- **CancelledError discipline.** New code MUST NOT catch `CancelledError`. Any `except` in handlers/services lists specific exception classes (`TelegramAPIError`, `ContactNotFoundError`, `asyncpg.PostgresError`, `ConnectionError`, `TimeoutError`). Bare `except Exception` is forbidden — the `try` block in `_build_calendar` (S3) is the only location and it's narrow (`except Exception` is documented to catch `calendar.different_locale → locale.Error`, which has no clean public exception type).
- **No `asyncio.Queue` / async generator additions.** S4 uses pure async/await + the existing TaskGroup in `fetch_card`.
- **`contextvars` propagation across closures** — `_lang_var` (set by `LangMiddleware`) propagates automatically into every `_make_on_save` / `_make_on_selected` closure since they run in the same task context as the handler. No manual `contextvars.copy_context()` needed.
- **No blocking calls** — `compute_track_a` and `build_track_a_line` are sync but pure-CPU and µs-fast (≤10-50 events per contact). Acceptable inside the event loop per skill rule "any sync I/O > 1ms blocks". Date arithmetic is C-level and far below the threshold.
- **`eager_task_factory` already enabled** in `main.py` (S1b). The `fire_and_forget_*_render` tasks may complete synchronously when Telegram edit is fast — eager factory skips ~8.87 µs scheduling overhead per call.

**Error-handling decisions (skill alignment — `error-handling-patterns`):**
- **No new exception hierarchy for Track A.** `PeriodService` is a thin orchestrator — it never wraps DB errors. `asyncpg.ForeignKeyViolationError` / `UniqueViolationError` / `SerializationError` propagate unchanged through `EventWriter.append` and `complete_and_schedule` (S1b "fail fast" policy: "programmer bug in caller; crash loudly"). `TelegramErrorMiddleware` catches → `logger.exception(...)` → error topic via `TelegramErrorHandler`. Trainee sees no error message; next refresh shows the correct state.
- **`ContactNotFoundError` READ-side race → PM-S4-6.** The dispatcher + every flow `on_save` / `on_selected` closure calls `card_fetcher.fetch_card(...)` which runs inside an `asyncio.TaskGroup` — it wraps `ContactNotFoundError` in `ExceptionGroup`. Our handlers do NOT explicitly `except* ContactNotFoundError`; `TelegramErrorMiddleware` receives the group. Trainee perception: callback answered (`CallbackAnswerMiddleware(pre=True)`) but nothing changes visually. Next refresh (or `[◀ К списку]`) re-fetches the list without the deleted contact. Acceptable. Alternative — handle the error group and pop a "karta ne naydena" popup — deferred; matches S2's list-open pattern where `PotListOpen` DOES pop the popup because it's the only chance to handle it before navigation. For card clicks, silent-middleware-log matches our "audit trail via logs" philosophy.
- **Log-or-raise discipline.** `PeriodService` logs INFO on success (`period_waiting_saved`, `coke_started_from_waiting`, etc.) — this is event-log telemetry, not error logging. It does NOT log-and-raise. On the rare error path (FK violation, PM-S4-5), it raises; the middleware logs.
- **Try-block scope — minimal.** No new `try/except` in S4 production code paths. Existing narrow blocks:
  - `SimpleCalendar(locale=...)` fallback in S3 `libs/flows/date_picker.py::_build_calendar` (kept as-is, narrow).
  - `msg.delete()` best-effort in S3 `libs/flows/text_input_llm.py::_on_input` and `_on_manual_input` (kept as-is).
- **Fail-fast validation at function top.** Every Track A handler returns early on:
  - `msg_id is None` — FSM session expired (`logger.warning(...)`, return).
  - `waiting_event_id is None` / `coke_event_id is None` when the save path expects an active event (`logger.warning(...)`, return).
- **No stamina retry on DB writes.** `.claude/rules/database.md §4`: local asyncpg Pool handles reconnection. Track A's `append` and `complete_and_schedule` inherit this policy.
- **Async error safety** — covered in §"Async-pattern decisions" above (fire-and-forget with `add_done_callback`, no CancelledError swallow, `except*` pattern inherited from S2).
- **Anti-pattern scan clean** — no `except Exception: pass`, no broad `except Exception` in business logic, no `except KeyError` on dict (using `.get()` with default), no log-and-re-raise, no bare `create_task`, no `raise X` without `from e` (we do not raise new exceptions).

**Telegram-features decisions (skill alignment — `telegram-features`):**
- **aiogram "first handler wins" respected.** `PotCard.PERIOD` routing is added INSIDE S2's `handle_pot_card_action` (Task 8), NOT as a sibling router — otherwise S2's catch-all `PotCard.filter()` consumes the event and our dispatcher never fires. Sub-card buttons use a distinct callback prefix (`PeriodSub`, prefix=`psub`) so no collision with `PotCard`.
- **Sub-router registration order.** `track_a.register_all(parent_router, container)` (Task 15) registers in this order: sub-card single-event buttons (PeriodSub back/finish) → per-flow DatePicker instances (coke_start, period_reschedule, period_waiting) → per-flow TextInputLLM instances (period_cancel, coke_stop). Each uses a distinct `PeriodSub` action in its `entry_filter`, so ordering affects only test discoverability, not runtime behaviour.
- **Callback-data bytes under limit.** Worst case: `PeriodSub(action=PeriodSubAction.WAITING_RESCHEDULE).pack()` = `psub:waiting_reschedule` = **22 bytes** (64-byte limit, ~2.9× headroom). All 7 `PeriodSubAction` values fit. Test enforces via `test_all_period_sub_actions_pack_under_limit` (Task 5).
- **`CallbackAnswerMiddleware(pre=True)` discipline.** Handlers that do NOT set dynamic popup text use default auto-answer — no `@flags.callback_answer(pre=False)` + no `callback_answer` kwarg. Applies to: `handle_period_entry`, `handle_waiting_back`, `handle_coke_back`, `handle_finish_coke`. Handlers that DO set text (S2's `handle_pot_card_action` for disabled popups) keep `@flags.callback_answer(pre=False)`.
- **FSM strategy + events_isolation (S1b) inherited.** All flow FSMs (PeriodWaitingPickerSG, CokeStartPickerSG, PeriodReschedulePickerSG, PeriodCancelSG, CokeStopSG) get per-(bot_id, chat_id, user_id, thread_id) isolation automatically. Parallel click on same sub-card → second click waits up to 60s default for first handler.
- **`edit_message` error matrix inherited.** `libs/telegram/edit_message.py` (S2) already handles: `"message is not modified"` → debug log no-op; `"message to edit not found"` → warning, abandon; `TOPIC_CLOSED / MESSAGE_THREAD_INVALID / THREAD_NOT_FOUND` → clear thread_id in Redis (S1b `RedisPotentialSession.clear_thread_id`), user re-/start recovers. No new per-handler error handling needed in S4 render paths.
- **No new `TelegramRetryAfter` handling.** 429 on `edit_message` is rare (edits to same message are lenient). If it happens, the fire-and-forget render task logs via `_on_done` callback and drops — trainee clicks again. Session-level retry middleware is an S7 consideration, not S4.
- **`BUTTON_DATA_INVALID` impossible by construction.** Longest pack = 22 bytes.
- **`MESSAGE_TOO_LONG` impossible.** Sub-card texts are ≤ 150 chars; main card ≤ 1200 chars (header + tracks + keyboard label overflow if >4096).
- **No new `TelegramBadRequest` strings to handle.** S4 adds no new patterns beyond S2's.
- **Rate-limit analysis.** Worst-case trainee clicks through 10 states in 3 seconds → 10 `edit_message` calls on ONE chat (~3.3/s). Under 1/s per chat soft limit for non-edits; edits are more lenient. If Telegram rejects, the edit fails and the next click rerenders. Acceptable for S4 throughput; not worth pre-emptive per-chat throttle.
- **No `sendMessageDraft` / colored buttons / paid media / stars** — out of S4 scope.
- **FSM data "`contact_id` missing" guard.** Every Track A handler reads `contact_id = data.get("contact_id")` and returns with a warning log if missing. Survives the PM-S4-3 `state.set_state(None)` semantics (FSM data preserved on cancel) but gracefully handles the 7-day TTL expiry edge case. Never calls `int(data["contact_id"])` raw.

**Structured-logging decisions (skill alignment — `structured-logging`):**
- **One `structlog.get_logger(__name__)` per module.** Applied across all new files: `period_service.py`, `track_a_line.py`, `dispatcher.py`, each picker/flow module, `sub_period.py`, `sub_coke.py`.
- **Event name catalog (all snake_case verb phrases):**
  - `PeriodService` success paths (INFO): `period_waiting_saved`, `coke_started_from_waiting`, `period_waiting_rescheduled`, `period_waiting_cancelled`, `coke_finished`, `coke_stopped` — all with `contact_id`, `telegram_id`, `event_id` kwargs.
  - Dispatcher (INFO): `track_a_dispatch_picker`, `track_a_dispatch_sub_period`, `track_a_dispatch_sub_coke` (with `from_kind` / `contact_id` / `telegram_id`).
  - Dispatcher defensive (WARNING): `track_a_dispatch_no_contact_id`, `track_a_dispatch_unknown_kind`.
  - Sub-card handlers (INFO): `track_a_back_to_main_from_waiting`, `track_a_back_to_main_from_coke`.
  - Missing-active-event guards (WARNING): `finish_coke_no_active_coke`, `reschedule_no_active_waiting`, `coke_start_no_active_waiting`, `period_cancel_no_active_waiting`, `coke_stop_no_active_coke`.
  - Render fire-and-forget failures (ERROR via `_on_done`): `background_sub_period_render_failed`, `background_sub_coke_render_failed` — include `task_name` + `exc_info=task.exception()`.
- **No PII in any logged kwarg.** Only integer IDs (`contact_id`, `telegram_id`, `event_id`), enum values (`kind`), and `previous_event_id`. Never `contact.name`, phones, emails, `reason_ru` free text. The `reason_ru` / `reason_uz` payload fields are persisted to DB for later UI display — NOT logged.
- **Log OR raise, not both.**
  - Services log INFO on success and propagate errors (middleware logs once).
  - Handlers log WARNING and return on "no active event" guards (they're the final handler — nothing upstream can log).
  - On `ForeignKeyViolationError` (PM-S4-5) / `ContactNotFoundError` (PM-S4-6) — handlers do NOT catch; middleware's `logger.exception(...)` fires via `TelegramErrorMiddleware` → TelegramErrorHandler → error topic.
- **No aggregation needed.** `compute_track_a` is pure-function; no per-event logging inside the fold loop. Single event emission happens in `EventWriter.append` / `complete_and_schedule` inside `CandidateEventsRepository` (S1b already logs `event_appended`).
- **contextvars inherited.** `user_id` + `update_type` bound by `LoggingContextMiddleware` (S1b `libs/middleware/dispatcher/logging_context.py`); propagate into every Track A handler + service log line automatically — no `bind_contextvars` calls added in S4.
- **No `log.info` in hot loops.** All Track A handler log calls fire at most once per click.
- **DEBUG discipline.** We do NOT add `log.debug` for deterministic data (per-request language, role) — those already live in middleware (S1b). S4 handlers log INFO because each call represents a state transition worth auditing, not static per-request data.
- **`log.exception` not used directly in S4 code.** We don't catch exceptions for logging — the render-task `_on_done` callback uses `logger.error(..., exc_info=task.exception())` which is the non-catching equivalent (Skill §"Exception Logging" accepts both forms).
- **No custom processors / `DropEvent`** added. `foreign_pre_chain` + noisy-logger suppression inherited from `libs/logging_config.py` (S0).

**Type-tightening decisions (skill alignment — `tighten-types`):**
- **Modern syntax throughout.** `X | None` (no `Optional`), `list[int]` / `dict[str, Any]` / `tuple[int, int]` (no `typing.List`/`typing.Dict`/`typing.Tuple`). `from __future__ import annotations` at the top of every new module makes forward refs work without quoting.
- **Third-party types imported directly:** `aiogram.Bot`, `aiogram.Router`, `aiogram.F`, `aiogram_calendar.SimpleCalendar`, `asyncpg.Pool`, `dishka.Scope`, etc.
- **`collections.abc` for wide input types:** `compute_track_a(events: Iterable[CandidateEvent], *, now: date) -> PeriodTrackState` — the fold accepts any iterable; callers pass `list[CandidateEvent]` from the repo, tests may pass any Iterable. We materialize once inside via `[e for e in events if _is_track_a(e)]`.
- **`Final` on module-level constants** — `_TRACK_A_SCHEDULED_KINDS: Final[frozenset[str]]`, `_TRACK_A_REASON_CODES: Final[frozenset[str]]`, `_DD_MM_YYYY: Final[str]`. Communicates "this is a constant" to readers + mypy.
- **`PeriodTrackState` is `@dataclass(frozen=True, slots=True)`** with all 13 fields typed (`kind: TrackStateKind`, `expected: date | None`, `overdue_days: int`, etc.) — no `Any`, no missing annotations.
- **`PeriodService.__slots__ = ("_events",)` + typed `__init__(..., events: EventWriter) -> None`** — sufficient without class-level attribute annotations (project convention; matches S2 services).
- **Every `build_router`, `_make_*` factory, and handler function has full parameter + return type annotations.** No bare `None`-returning handlers; all end with `-> None`.
- **TypedDict for event payload construction — OPTIONAL, deferred.** `PeriodService` builds `dict[str, Any]` payloads matching 4 distinct event-payload shapes. Tightening to per-event `TypedDict` (`WaitingPeriodPayload`, `CokeCoursePayload`, `ActionExtendedPayload`, `ActionCancelledPayload`) would catch field-name typos at type-check time. Adds 4 small types, ~30 LOC. **Decision:** defer — the service is tiny (6 methods), fully tested in Task 7 (test asserts exact dict shape), and per-event TypedDicts for 4 of 12 event types creates asymmetry with uncovered ones (`analysis_submitted`, `analysis_result`, etc., arriving in S5-S6). Revisit after S6 when all 12 event types are shipped; then either introduce a complete TypedDict family or accept the `dict[str, Any]` convention. Logged in `PROGRESS.md` as defer-able.
- **No `Any` in public signatures.** All Protocol methods, service methods, and handler function parameters have concrete types. `dict[str, Any]` appears only for JSONB `payload` field on `CandidateEvent` Pydantic model (S1b, inherited).
- **`@overload` — not needed.** No function in S4 has narrowable union returns; `compute_track_a` returns a single type, services return `int`/`tuple[int, int]`.
- **No redundant in-body annotations** — no `x: SomeType = some_func(...)` patterns; every variable annotation is either initial declaration or a `Final` constant.
- **`Self`** — not used; no fluent-interface methods in S4.

**Try/except audit decisions (skill alignment — `try-except`):**
- **S4 adds ZERO new `try/except` blocks.** Every error path relies on either (a) early-return guards (`if contact_id is None: return`) or (b) middleware catching propagated exceptions.
- **Inherited try blocks from S2/S3 unchanged:**
  - `libs/flows/date_picker.py::_build_calendar` — `except Exception` wrapping `SimpleCalendar(locale=...)`. Documented reason: catches `locale.Error` (base `Exception`) from `calendar.different_locale`. Broader than ideal — a future refactor could narrow to `except locale.Error`, but `calendar.different_locale` doesn't expose a clean public exception type. Acceptable as-is.
  - `libs/flows/text_input_llm.py::_on_input` / `_on_manual_input` — `except TelegramAPIError` wrapping `msg.delete()` (best-effort trainee-message cleanup).
- **No `except KeyError / AttributeError / IndexError / TypeError`** anywhere in S4 new code. Dict access uses `.get(key)` with default, or `data.get(key) or guard`. Payload reads in `compute_track_a` use `p.get("kind")`, `p.get("previous_event_id")` (payload is JSONB from DB — missing keys by design for event types we don't handle).
- **No `except Exception` in middle of logic.**
- **PM-S4-5 / PM-S4-6 races deliberately NOT caught** — both `asyncpg.ForeignKeyViolationError` (save into deleted contact) and `ContactNotFoundError` (fetch deleted contact) propagate through `PeriodService` / `card_fetcher` unchanged. `TelegramErrorMiddleware` is the final handler (it logs once + swallows for the user — callback already answered via `CallbackAnswerMiddleware(pre=True)`). Per skill rule "context determines whether try/except is appropriate": a rare external-state race is the correct place for middleware to absorb the error, not a per-handler try block that would need to mock a specific UI fallback for every flow.
- **No nested try/except.** No re-raising in the service layer (we don't wrap DB errors). No retry loops (stamina handles LLM; no other external I/O in S4).

**Pre-mortem findings (skill alignment — `pre-mortem`):**

Fragility catalogue pass over the S4 plan identified these future-bug scenarios. Already captured PM-S4-1..6; adding PM-S4-7..10 below.

**PM-S4-7 — Event-append ordering inside `complete_and_schedule` is semantic, not cosmetic.** (Fragility type: non-atomic compound operation / implicit ordering.)
- *Scenario:* Developer refactors `CandidateEventsRepository.complete_and_schedule` to parallel-insert both rows (to "save a round-trip") or reorders `completed_row` and `scheduled_row` insertions. The transaction is still atomic and both events land, but their `created_at` / `id` ordering flips.
- *Why it breaks:* `compute_track_a` folds events in `created_at, id` order. `action_completed(period_started)` must arrive BEFORE `action_scheduled(coke_course)` so the fold clears `waiting_event_id` first, then installs `coke_event_id`. Reversed order: the fold hits scheduled-coke first (no active waiting to attach to), then completed-period (which matches nothing). Result: track A state stuck between WAITING_PERIOD (with stale waiting_event_id) and COKE_ACTIVE (created twice because of the `case ACTION_SCHEDULED if kind == coke_course` branch). Rendering looks wrong; trainee confused.
- *Hardening:* Add explicit doc comment on `complete_and_schedule` stating the order contract. Scenario test from Task 16 (A: waiting → coke start) asserts the final track_a state after the transaction — this catches the regression IF the repo is mocked to return IDs in arbitrary order. Consider adding a repo-level test that asserts `SELECT * FROM candidate_events WHERE contact_id = $1 ORDER BY created_at, id` for the transaction returns `[completed, scheduled]` in that order.

**PM-S4-8 — Scattered JSONB payload key strings.** (Fragility type: stringly-typed contract.)
- *Scenario:* Developer adds a new `PeriodService` method (e.g. for a V2 "skip waiting period" feature) and mistypes `"expected_date"` as `"expectedDate"` (camelCase accidentally copied from API docs). The DB accepts it (JSONB has no schema). `compute_track_a` reads `date.fromisoformat(str(p["expected_date"]))` → raises `KeyError` on all subsequent folds for that contact. Alternatively: mistypes `"coke_course"` → fold doesn't classify the event as Track A → events silently hidden from state.
- *Why it breaks:* No type system links writer dict literals to reader key lookups. Test with the correct shape passes; the bug only surfaces in production with the typo'd event.
- *Hardening:* **Task 17 deferred TypedDict plan** addresses this — revisit after S6. Interim: the Task 7 tests assert EXACT dict equality (`assert kwargs["payload"] == {"kind": "period_waiting", "expected_date": "2026-04-25"}`), which catches mistypes on the writer side. Add a round-trip test that writes via `PeriodService`, reads via `CandidateEventsRepository.get_for_contact`, runs `compute_track_a`, asserts the resulting `PeriodTrackState` is fully populated. Catches end-to-end string contracts.

**PM-S4-9 — `compute_track_a` assumes event-log chronological order.** (Fragility type: assumption baked into transformation.)
- *Scenario:* Developer adds a `DESC` index hint to `CandidateEventsRepository.get_for_contact` (intending to speed up "latest-event-wins" queries elsewhere). Or a future query optimizer chooses a different index scan, delivering events out of insertion order.
- *Why it breaks:* The fold's `waiting_chain_ids` and `coke_chain_ids` sets grow as events arrive; ACTION_EXTENDED events reference their `previous_event_id` — which MUST have been seen first. Out-of-order delivery: ACTION_EXTENDED arrives before its target's chain anchor; our chain check `prev in waiting_chain_ids` returns False; extension silently ignored; `extension_count` stays at 0 regardless of how many reschedules happened.
- *Hardening:* Add a docstring assertion on `get_for_contact`: "MUST return events in ascending created_at, id order — `compute_track_a` is a chronological fold and breaks on out-of-order input." Add a `@pytest.mark.xdist_group("call_bot_db")` test in `tests/potential/repositories/test_candidate_events_repo.py` that inserts 3 events with known timestamps and asserts `get_for_contact` returns them ascending. If speed becomes an issue, switch `compute_track_a` to `sorted(events, key=lambda e: (e.created_at, e.id))` at the top — makes the fold order-independent, at O(n log n) cost on ~10-50 events (negligible).

**PM-S4-10 — Date-arithmetic timezone implicit contract.** (Fragility type: invisible invariant / version-coupled assumption.)
- *Scenario:* Developer adds a background job that writes `action_scheduled(kind=coke_course, start_date=...)` based on UTC today rather than `business_today()` (e.g., a nightly reconciliation task running in a Docker container with `TZ=UTC`). The `start_date` ISO string is still a valid date, but it's 1 day ahead/behind the trainee's Tashkent-local "today".
- *Why it breaks:* `compute_track_a`'s post-fold branch computes `coke_day = (now - coke_start).days + 1` where `now = business_today()` (Asia/Tashkent) and `coke_start = date.fromisoformat(start_date)` (TZ-naive). If start_date was written at 23:30 UTC on day N = 04:30 Asia/Tashkent on day N+1, the stored `start_date` is day N (UTC) but trainee sees it as day N+1. Coke day counter is off-by-one for the rest of the course.
- *Hardening:* Every timestamp / date in Track A write paths MUST come from `business_today()` (or `now_tashkent()` for timestamps). Codify the rule in `.claude/rules/database.md` (Track A section) + add a service-level test that patches `business_today()` and asserts the stored `start_date` matches the patched value. Long-term: consider storing `start_date` as `date` column (not JSONB string) with a CHECK constraint that uses a timezone-aware function — out of S4 scope.

**Testing-strategy decisions (skill alignment — `python-testing-strategies`):**
- **Testing pyramid fully covered:**
  - Unit (services): `test_period_service.py` — 6 methods × AsyncMock `EventWriter`. Covers payload-shape exact-dict assertions.
  - Unit (pure functions): `test_period.py` — `compute_track_a` across 14 scenarios + Hypothesis property.
  - Render tests: `test_track_a_line.py`, `test_sub_period.py`, `test_sub_coke.py` — text + keyboard + UZ branch per file.
  - Template tests: `test_period_templates.py` — UZ-branch assertion per spec `templates.md §11`.
  - Integration (handlers): `test_dispatcher.py`, `test_sub_card_buttons.py`, per-flow picker tests. Module-level helpers tested with AsyncMock (S2 convention; keeps test harness lightweight).
  - E2E scenarios: `test_track_a_full_cycle.py` — 4 full cycles via MockTelegramBot (Task 16).
- **`@pytest_asyncio.fixture` + `@pytest.mark.asyncio`** on every async fixture/test ✓. Inherited from S3 auto-mode config.
- **stamina `set_testing(True)`** autouse in root conftest (S0 baseline) — retries disabled in all S4 tests.
- **Mock at service boundary** ✓ — tests mock `CardFetcher`, `EventWriter`, `PeriodService`, `ListPageFetcher`, never `asyncpg.Pool` or `aiogram.Bot` directly.
- **Factory fixture layout fix.** Move `_make_contact` helper out of `test_sub_period.py` into a proper `tests/potential/features/potential_pipeline/render/conftest.py` fixture so `test_sub_coke.py` imports it as `def test_foo(make_contact)`, not `from tests.potential... import _make_contact` (which breaks under pytest's import-mode=importlib). Add to Task 6 (render tests).
- **Parametrize dispatcher branches.** Task 8's test file should use `@pytest.mark.parametrize("kind, target_fn", [(EMPTY, "enter_period_picker"), (WAITING_PERIOD, "render_sub_period"), (COKE_ACTIVE, "render_sub_coke"), (CLOSED_SUCCESS, "enter_period_picker"), (CLOSED_NEGATIVE, "enter_period_picker")])` with a single test body — 5 cases × 2 LOC vs 5 separate 30-LOC tests. Clearer coverage + less boilerplate.
- **Pre-mortem hardening tests — NEW Task 16.5.** Add these three regression tests alongside the E2E scenarios:
  - **PM-S4-7 test (integration, real DB):** In `tests/potential/repositories/test_candidate_events_repo.py` add `test_complete_and_schedule_preserves_order`: call the method with distinct payloads; immediately `get_for_contact(contact_id)`; assert `rows[0].event_type == ACTION_COMPLETED and rows[1].event_type == ACTION_SCHEDULED`. Marked `pytestmark = pytest.mark.xdist_group("call_bot_db")` module-level.
  - **PM-S4-9 test (integration, real DB):** In the same file add `test_get_for_contact_returns_chronological`: insert 3 events with explicit `created_at` spanning 2 ms apart (then reverse insertion order by flipping a loop); assert `get_for_contact` returns them ascending regardless of insert order.
  - **PM-S4-10 test (unit):** In `test_period_service.py` add `test_save_waiting_period_uses_business_tz`: patch `libs.common.time.business_today` to return `date(2026, 4, 25)`; call `service.save_waiting_period(..., expected_date=date(2026, 4, 30))`; assert `event_writer.append.await_args.kwargs["payload"]["expected_date"] == "2026-04-30"`. Then: patch `business_today` to return different date, re-run, assert stored value still equals the arg-provided date (proves the service doesn't derive dates from `business_today` itself). The real timezone contract is upstream (callers MUST pass `business_today()` for "today" defaults); document in service docstring.
- **Testing scope during S4.** Per CLAUDE.md rule: `pytest tests/call_bot/ tests/libs/ tests/potential/` (~15s) after every task. Full-suite `pytest tests/` only before merge to main. visa_bot tests deliberately skipped during S4.
- **No sleep in tests** ✓ — all tests use direct awaits or mocked time.
- **AAA structure enforced** — every test in plan code follows Arrange / Act / Assert with blank-line separators.
- **One concept per test** ✓ — test names are specific (`test_waiting_period_overdue`, `test_closed_success_full_course`); none contain "and".

**Test-quality decisions (skill alignment — `test-quality`):**
- **Hypothesis properties extended.** Task 3 adds these properties on top of determinism + kind-subset:
  - `coke_total_days >= 0` when `kind in {CLOSED_SUCCESS, CLOSED_NEGATIVE}`.
  - `overdue_days >= 0` in every returned state.
  - `extension_count >= 0` in every returned state.
  - **Presence invariant:** if any `ACTION_SCHEDULED(kind=period_waiting)` appears in the input, final `state.kind != EMPTY` (the fold must have classified it).
  - **Boundary:** for event list sizes in `[0, 10]`, fold never raises (already covered by fold-exhaustiveness default).
- **Strategies centralized in `tests/strategies.py`.** Move the Hypothesis strategies `_event_kind` + `_scheduled_event_pair` inlined in `test_period.py` into module-level functions `track_a_scheduled_event()` and `track_a_event_sequence()` inside the project's existing `tests/strategies.py` (shared root file). Keep the test file importing: `from tests.strategies import track_a_event_sequence`. Matches the skill rule "central file `tests/strategies.py` — all domain strategies in one place" and enables S5/S6 to reuse them for track B/C property tests.
- **Hypothesis settings.** Use the project's existing `dev` profile (50 examples, 400 ms deadline) and `ci` profile (200 examples, no deadline). No per-test `@settings(max_examples=100)` overrides except where justified — the Task 3 draft does this; the final plan adjusts to default profiles.
- **Manual mutation analysis (mutmut unavailable on Python 3.13).** CLAUDE.md rule — mutmut is NOT used; Step 18.2 runs manual mutation analysis. Expand the mutation targets list from 2 to 6 for Track A:
  1. **Cancel preserves FSM data (PM-S4-3):** drop `state.set_state(None)` in favour of `state.clear()` in a flow cancel path → scenario test D (reschedule-then-cancel) must fail because sub-period render reads contact_id=None.
  2. **Payload field name (PM-S4-8):** mistype `"expected_date"` as `"expected_dt"` in `PeriodService.save_waiting_period` → service unit test asserting exact dict must fail.
  3. **Chain-id check:** flip `prev in waiting_chain_ids` to `prev not in waiting_chain_ids` in `compute_track_a` ACTION_EXTENDED branch → `test_waiting_period_extension_count` must fail (extension_count goes from 2 to 0).
  4. **Overdue boundary:** change `max(0, (now - expected).days)` to `max(1, ...)` → `test_overdue_days_at_boundary_is_zero` must fail.
  5. **Day-1 calculation:** drop `+ 1` in `(now - state.coke_start).days + 1` → `test_coke_active_day_7` must fail (7 → 6).
  6. **Reason-code comparison:** change `ReasonCode.COKE_COURSE_FINISHED.value` comparison to `ReasonCode.PERIOD_STARTED.value` in CLOSED_SUCCESS branch → `test_closed_success_full_course` must fail (kind stays COKE_ACTIVE).
- **Test assertion quality.** Service unit tests (Task 7) assert EXACT `payload` dict equality — not `.call_count == 1` alone. This catches both field-name typos AND field-value mistakes. Same pattern for compute_track_a scenario assertions (full equality on state fields, not just `kind`).
- **Render tests check full output.** `test_track_a_line.py` asserts exact string match for RU cases and substring for UZ (where date formatting stays ISO) — snapshot-style coverage of all 8 main-card states. This makes the template a type-locked contract: any change in the templates file that breaks rendering fails a test.
- **Scenario tests assert on MOCKED service call args + post-render card content.** Not just "button clicked once" — the full pipeline from callback to DB payload to re-render is verified per Task 16.
- **`asyncio_mode = "auto"` in pyproject.toml (S0) — no `@pytest.mark.asyncio` decorators needed** on async tests. Plan code uses the decorator anyway for explicit-is-better clarity; that's backward-compatible with auto mode.
- **Target 80% manual-mutation kill rate** on `PeriodService` + `compute_track_a`. If any mutation survives AND cannot be justified as equivalent, write the missing test before marking Step 18.2 complete.

**PM-S4-6 — `ContactNotFoundError` on card-fetch between click and save.** Archived or deleted contact between the time the dispatcher opens a flow and the user clicks save → `card_fetcher.fetch_card` raises `ExceptionGroup[ContactNotFoundError]`. **Mitigation:** none specific; middleware catches; no user-visible popup. Re-evaluate in S7 when the "return-to-queue from history" path surfaces more contact-deletion races.

**PM-S4-5 — `ForeignKeyViolationError` on archived-contact race.** Two trainees can theoretically: trainee A opens card, trainee B archives the contact (`contact_archived` event + `move_to_trash` RPC cascades `DELETE FROM candidate_events`), trainee A clicks `[💊 Пьёт коки]` → `PeriodService.save_waiting_period` → `INSERT INTO candidate_events` → `ForeignKeyViolationError`. **Mitigation:** none in `PeriodService` — the error propagates through the handler to `TelegramErrorMiddleware` → owner sees in error topic. From trainee A's perspective: no UI feedback (the `CallbackAnswerMiddleware(pre=True)` already answered the click); next refresh shows the contact gone from her list (S2 list filters by `assigned_to`, archived contacts have `assigned_to=NULL`). The handler does NOT pre-check via `compute_finality` because: (a) the check would race the same way; (b) extra DB round-trip on every click; (c) the event-log model already encodes "if you got here, the click was valid at the moment of click". Acceptable end-state.

**Database invariants (verified — no S4 migration required):**
- `candidate_events` table + `contacts.pipeline_added_at` + indexes (`idx_events_contact_created_desc`, `idx_contacts_pipeline_active`) all already present from S1b.
- `EventType` enum already carries `ACTION_SCHEDULED / ACTION_EXTENDED / ACTION_COMPLETED / ACTION_CANCELLED`. No new event types.
- `TrackStateKind` enum already carries `WAITING_PERIOD / COKE_ACTIVE / COKE_CLOSED / CLOSED_SUCCESS / CLOSED_NEGATIVE` (added speculatively in S2). `COKE_CLOSED` is unused after this plan — we delete it in Task 1 (replaced by `CLOSED_SUCCESS` for finished + `CLOSED_NEGATIVE` for stopped per `compute_track_a` per-track interpretation).
- `ReasonCode` enum is currently the placeholder `_PLACEHOLDER`. Task 1 populates it: `PERIOD_STARTED / COKE_COURSE_FINISHED / PERIOD_CANCELLED / STOPPED_COKE`.
- All event payloads use the bilingual contract `{reason_ru, reason_uz, original_lang, normalized_by_llm}` from S3 — no schema changes.

**Non-goals (explicitly out of scope for S4):**
- Track B (analyses) handlers — Phase S5.
- Track C (other) handlers — Phase S6.
- Final/archive/return-to-queue handlers — Phase S6.
- History sub-card (`[📜 История]`) — Phase S7.
- Filter menu wiring — Phase S7.
- `TopicFilter` wiring on the potential router — deferred (S2+ note in `.claude/rules/middleware.md §18`).
- New Postgres migration — none required (event store already exists).
- Modifying `compute_track_b` / `compute_track_c` — they stay as the S2 `EMPTY` stubs.
- Modifying `compute_card_mode` / `compute_finality` — already final from S2.
- Server locale changes — Dockerfile already installs `ru_RU.UTF-8` + `uz_UZ.UTF-8` (Phase S3 bug-fix commit `2ccf53d`).

---

## File Structure

### Created

| Path | Responsibility |
|------|----------------|
| `potential/features/potential_pipeline/handlers/track_a/__init__.py` | Sub-package marker + `register_all(parent_router)` — wires flow routers + sub-card handler router. |
| `potential/features/potential_pipeline/handlers/track_a/dispatcher.py` | `handle_period_entry` — `PotCard.PERIOD` click router: empty/closed → DatePicker entry, waiting_period → render sub-period, coke_active → render sub-coke. Module-level helper + `create_period_dispatcher_router()`. |
| `potential/features/potential_pipeline/handlers/track_a/sub_card_buttons.py` | `handle_period_sub_back`, `handle_coke_sub_back`, `handle_finish_coke` — non-flow sub-card actions (back, single-event finish). Module-level helpers + `create_period_sub_card_router()`. |
| `potential/features/potential_pipeline/handlers/track_a/period_waiting_picker.py` | `PeriodWaitingPickerSG` (FSM group) + `build_router(deps)` factory — `DatePickerFlow` instance for `expected_date`. |
| `potential/features/potential_pipeline/handlers/track_a/coke_start_picker.py` | `CokeStartPickerSG` + `build_router(deps)` — `DatePickerFlow` instance for coke `start_date` (called from sub-period `[💊 Пьёт коки]`). |
| `potential/features/potential_pipeline/handlers/track_a/period_reschedule_picker.py` | `PeriodReschedulePickerSG` + `build_router(deps)` — `DatePickerFlow` instance for `[📅 Перенести]` from sub-period. |
| `potential/features/potential_pipeline/handlers/track_a/period_cancel_flow.py` | `PeriodCancelSG` + `build_router(deps)` — `TextInputWithLLMFlow` instance for `[❌ Отменить]` from sub-period. |
| `potential/features/potential_pipeline/handlers/track_a/coke_stop_flow.py` | `CokeStopSG` + `build_router(deps)` — `TextInputWithLLMFlow` instance for `[❌ Перестала пить]` from sub-coke. |
| `potential/features/potential_pipeline/render/sub_period.py` | `build_sub_period_text` + `build_sub_period_keyboard` + `render_sub_period` + `fire_and_forget_sub_period_render` (separate `_pending` set + `add_done_callback`). |
| `potential/features/potential_pipeline/render/sub_coke.py` | `build_sub_coke_text` + `build_sub_coke_keyboard` + `render_sub_coke` + `fire_and_forget_sub_coke_render`. |
| `potential/features/potential_pipeline/render/track_a_line.py` | `build_track_a_line(state, lang) -> str` — pure formatter for the main-card Track A row across all 8 states (table `main-card.md §"Все состояния трека А"`). Reused by `_build_mode_body` and by `format_candidate_state_lines` in `render/formatting.py`. |
| `potential/features/potential_pipeline/templates/period_templates.py` | `PeriodWaitingTemplates`, `CokeActiveTemplates`, `PeriodCancelTemplates`, `CokeStopTemplates`, `PeriodMainLineTemplates` — bilingual labels, prompts, confirm/manual texts, hint tables. |
| `potential/services/period_service.py` | `PeriodService` (services-layer): `save_period_waiting`, `start_coke_from_waiting`, `extend_period_waiting`, `cancel_period_waiting`, `finish_coke`, `stop_coke`. Each method takes primitives (no Telegram types) + writes events via `EventWriter`. Also exposes `PeriodTopicTriggers(Protocol)` consumer of `CardDataFetcher` for re-rendering after save. |
| `potential/providers/period_service.py` | `PeriodServiceProvider` (REQUEST scope) — `PeriodService → AnyOf[PeriodService, PeriodWaitingSaver, CokeStartTransition, PeriodReschedule, PeriodCanceller, CokeFinisher, CokeStopper]`. Six narrow Protocols on `period_service`'s public methods (one per use-case, ISP). |
| `tests/potential/services/track_state/test_period.py` | Replace S2's `assert kind == EMPTY` smoke test with full `compute_track_a` coverage: 9 unit tests over the 8 main-card states + 1 transition test; 1 hypothesis property — fold-determinism (same events → same state) + monotonic order invariance. |
| `tests/potential/features/potential_pipeline/render/test_track_a_line.py` | Snapshot all 8 states bilingual (16 cases). |
| `tests/potential/features/potential_pipeline/render/test_sub_period.py` | Sub-card text + keyboard for waiting / overdue / extension-N. UZ branch test. |
| `tests/potential/features/potential_pipeline/render/test_sub_coke.py` | Sub-card text + keyboard for day-1 / day-7 / day-21 / day-22+. UZ branch test. |
| `tests/potential/features/potential_pipeline/handlers/track_a/__init__.py` | Package marker. |
| `tests/potential/features/potential_pipeline/handlers/track_a/test_dispatcher.py` | `handle_period_entry` unit: dispatches each `track_a.kind` to the right render or DatePicker entry. |
| `tests/potential/features/potential_pipeline/handlers/track_a/test_sub_card_buttons.py` | `handle_period_sub_back`, `handle_coke_sub_back`, `handle_finish_coke` unit tests with AsyncMock. |
| `tests/potential/services/test_period_service.py` | `PeriodService` unit tests: each method appends correct event payload, transactional 2-event uses `complete_and_schedule`, errors propagate. |
| `tests/potential/scenarios/test_track_a_full_cycle.py` | E2E scenarios via `MockTelegramBot` + `PotentialMockHolder`: (a) waiting → coke start → finished → main card refreshed; (b) waiting → cancel with reason; (c) waiting → reschedule (extension count grows); (d) coke → stopped with reason. |
| `tests/libs/flows/test_date_picker_entity_id.py` | Regression test for the `entity_id` extension introduced in Task 3: `OnSelected` receives the FSM-stored entity id. |
| `docs/plans/2026-04-22-phase-s4-track-a-period-coke.md` | This plan. |

### Modified

| Path | Change |
|------|--------|
| `libs/flows/date_picker.py` | Extend `OnSelected = Callable[[Bot, int, int, int, int, date], Awaitable[None]]` — add `entity_id: int` as the 4th positional argument (after `thread_id`). The `_on_calendar_step` body reads `entity_id = int(data[config.entity_id_key])` BEFORE `state.clear()` and forwards it. Backwards-compat shim: NONE — there are zero existing callers (S3 only ships unit tests, all under our control). All affected DatePicker tests in `tests/libs/flows/test_date_picker.py` are updated in the same task. |
| `potential/models/track_state.py` | Replace stub `PeriodTrackState` with the rich model that carries every render + transition field (`expected`, `overdue_days`, `extension_count`, `waiting_event_id`, `coke_start`, `coke_day`, `coke_event_id`, `closed_at`, `closed_reason_code`, `coke_total_days`, `closed_reason_ru`, `closed_reason_uz`). All non-key fields default to safe sentinels (`None` / `0` / `""`) so factory constructors stay readable. |
| `potential/models/enums.py` | (a) Drop `TrackStateKind.COKE_CLOSED` — unused after S4 design; CLOSED_SUCCESS/CLOSED_NEGATIVE cover both finished and stopped coke. (b) Replace `ReasonCode._PLACEHOLDER` with the 4 S4 codes: `PERIOD_STARTED = "period_started"`, `COKE_COURSE_FINISHED = "coke_course_finished"`, `PERIOD_CANCELLED = "period_cancelled"`, `STOPPED_COKE = "stopped_coke"`. (c) Confirm `EventType` already carries the four needed values — no change. |
| `potential/services/track_state/period.py` | Replace S2 `EMPTY`-only stub with the full event-fold (Task 3 — code below). |
| `potential/services/track_state/__init__.py` | No code change — `compute_track_a` already exported. Verify import path stays stable. |
| `potential/features/potential_pipeline/callbacks.py` | Add `PeriodSubAction(StrEnum)` + `PeriodSub(CallbackData, prefix="psub")`. Members: `WAITING_BACK / WAITING_RESCHEDULE / WAITING_CANCEL / WAITING_START_COKE / COKE_BACK / COKE_FINISH / COKE_STOP`. Max packed bytes: `psub:waiting_reschedule` = 22 bytes — well under the 64-byte Telegram limit. |
| `potential/features/potential_pipeline/render/main_card.py` | Replace lines 47-49 (the `track_a_empty()` placeholder branch in `_build_mode_body`) with `build_track_a_line(card.track_a, lang=_lang_var.get())`. Add a `_TRACK_A_LINE_BUILDER` import. The `track_b_empty()` line stays as-is (S5 swaps it). |
| `potential/features/potential_pipeline/render/formatting.py` | `format_candidate_state_lines` (the list-row formatter) — replace the Track A placeholder branch with `build_track_a_line(...)`. List rows show the same line as the main card top-block. |
| `potential/features/potential_pipeline/__init__.py` | Add `track_a.register_all(parent)` after the existing `card_router` include. |
| `potential/providers/__init__.py` | No code change — auto-discovery picks up `period_service.py`. Verify with provider-discovery test. |
| `tests/potential/conftest.py` | Add `period_service: AsyncMock = field(default_factory=AsyncMock)` to `PotentialMockHolder` + `@provide(scope=Scope.REQUEST) def period_service(self) -> AnyOf[PeriodWaitingSaver, CokeStartTransition, PeriodReschedule, PeriodCanceller, CokeFinisher, CokeStopper]: return self._holder.period_service`. |
| `tests/potential/services/track_state/test_period.py` | Replaces the S2 stub test file (currently asserts `EMPTY` only). |
| `docs/potential/period-flow.md` | Verify ALL flows match implementation (waiting, coke, cancel, reschedule, перестала). Edit on drift. Confirm bilingual UI keys. |
| `docs/potential/main-card.md` | Verify "Все состояния трека А" table + "Правило иконки" still match the rendered output of `build_track_a_line`. Verify Режим 1 example shows new active states. |
| `docs/potential/db-schema.md` | Verify `action_scheduled / action_extended / action_completed / action_cancelled` payload shapes for Track A match what `PeriodService` writes. The `reason` field in payload examples uses the legacy single-string shape — flag this in the file's existing "old names" warning section so future readers know S3 ships `reason_ru` + `reason_uz` (already partially noted at line 86-100). |
| `docs/potential/architecture.md` | Mark S4 DONE in §17. Add a single line to §3.2 noting `compute_track_a` is now production code (S2 stub gone). No spec-text rewrites expected — code-vs-spec drift gets fixed in code per rule 1.1. |
| `.claude/rules/project-structure.md` | Add the 8 new files under `potential/features/potential_pipeline/handlers/track_a/`, the 3 new render files, the period_service module + its provider, and the new test files. |
| `.claude/rules/dependency-injection.md` | Add §22: `PeriodServiceProvider` (REQUEST scope) — 6 narrow Protocols + `AnyOf` + period service deps. |
| `.claude/rules/handlers.md` | Add §34 — Track A handler patterns: dispatcher reads `track_a.kind`; sub-card handlers stay ≤4 DI deps; flow saves go through `PeriodService`, not directly to repo (services-as-orchestrators rule). |
| `.claude/rules/development-plan.md` | Mark Phase S4 complete — move into completed list, drop from pending. |

---

## Task 0: Preflight verification

**Files:**
- Read: `pyproject.toml`, `potential/services/track_state/period.py`, `potential/models/enums.py`, `potential/models/track_state.py`, `libs/flows/date_picker.py`, `tests/libs/flows/test_date_picker.py`

- [ ] **Step 0.1: Confirm S3 baseline tests green**

Run: `uv run pytest tests/call_bot/ tests/libs/ tests/potential/ -x -q`
Expected: ≥1596 tests, 0 failures (matches PROGRESS.md S3 line). Do NOT start S4 on a red baseline.

- [ ] **Step 0.2: Confirm S3 LLM Phase 0.5 gate is recorded as passed**

Run: `grep -n "Phase 0.5 LLM sanity" PROGRESS.md`
Expected: line referencing `PASSED` for the §14.4 gate. If missing, halt — re-run the manual gate before S4.

- [ ] **Step 0.3: Confirm `aiogram-calendar` resolves**

Run: `uv run python -c "from aiogram_calendar import SimpleCalendar, SimpleCalendarCallback; print('ok')"`
Expected: prints `ok`.

- [ ] **Step 0.4: Confirm system locales installed (renderer prerequisite)**

Run: `locale -a | grep -E '(ru_RU|uz_UZ)\.utf8'`
Expected: both `ru_RU.utf8` and `uz_UZ.utf8` listed. If missing on the dev machine: `sudo locale-gen ru_RU.UTF-8 uz_UZ.UTF-8`. (Production Docker image installs them in the prod Dockerfile per commit `2ccf53d`.) DatePicker falls back to English on miss but UZ tests will be brittle.

- [ ] **Step 0.5: Inspect existing TrackStateKind values & confirm S2-introduced extras**

Run: `uv run python -c "from potential.models.enums import TrackStateKind; print([k.value for k in TrackStateKind])"`
Expected: `['empty', 'waiting_period', 'coke_active', 'coke_closed', 'analysis_active', 'other_active', 'closed_success', 'closed_negative']`. We will drop `coke_closed` in Task 2.

- [ ] **Step 0.6: Inspect existing ReasonCode**

Run: `uv run python -c "from potential.models.enums import ReasonCode; print([k.value for k in ReasonCode])"`
Expected: `['_placeholder']`. We replace the placeholder with 4 real codes in Task 2.

- [ ] **Step 0.7: Commit baseline if dirty**

```bash
git status
git diff --stat
# If no uncommitted changes, skip. Otherwise commit with a descriptive message before S4 work begins.
```

---

## Task 1: Update enums and `PeriodTrackState` model

**Why first:** Every downstream task (compute fold, render, handlers) imports these. Land them once before any caller is touched.

**Files:**
- Modify: `potential/models/enums.py`
- Modify: `potential/models/track_state.py`
- Modify: `tests/potential/models/test_enums.py` (S2 file)
- Create test: `tests/potential/models/test_track_state.py` (or extend existing)

- [ ] **Step 1.1: Write the failing enum test**

Open `tests/potential/models/test_enums.py` and add:

```python
def test_reason_code_has_track_a_codes() -> None:
    """Phase S4: ReasonCode populated with the 4 track A codes."""
    from potential.models.enums import ReasonCode

    values = {c.value for c in ReasonCode}
    assert values == {
        "period_started",
        "coke_course_finished",
        "period_cancelled",
        "stopped_coke",
    }


def test_track_state_kind_no_coke_closed() -> None:
    """Phase S4: COKE_CLOSED removed in favor of CLOSED_SUCCESS/NEGATIVE."""
    from potential.models.enums import TrackStateKind

    assert "coke_closed" not in {k.value for k in TrackStateKind}
```

- [ ] **Step 1.2: Run failing tests**

Run: `uv run pytest tests/potential/models/test_enums.py -x -q`
Expected: FAIL (ReasonCode is `_PLACEHOLDER`; `coke_closed` still present).

- [ ] **Step 1.3: Update `potential/models/enums.py`**

```python
class TrackStateKind(StrEnum):
    EMPTY = "empty"
    WAITING_PERIOD = "waiting_period"
    COKE_ACTIVE = "coke_active"
    # COKE_CLOSED dropped (S4): finished → CLOSED_SUCCESS, stopped → CLOSED_NEGATIVE.
    ANALYSIS_ACTIVE = "analysis_active"
    OTHER_ACTIVE = "other_active"
    CLOSED_SUCCESS = "closed_success"
    CLOSED_NEGATIVE = "closed_negative"


class ReasonCode(StrEnum):
    """Persisted reason codes — renaming requires data migration (PM-1)."""

    PERIOD_STARTED = "period_started"
    COKE_COURSE_FINISHED = "coke_course_finished"
    PERIOD_CANCELLED = "period_cancelled"
    STOPPED_COKE = "stopped_coke"
```

- [ ] **Step 1.4: Confirm enum tests pass**

Run: `uv run pytest tests/potential/models/test_enums.py -x -q`
Expected: PASS.

- [ ] **Step 1.5: Write the failing `PeriodTrackState` test**

Create `tests/potential/models/test_track_state.py`:

```python
"""Frozen-dataclass invariants for the rich PeriodTrackState (S4)."""

from __future__ import annotations

from datetime import date

import pytest

from potential.models.enums import TrackStateKind
from potential.models.track_state import PeriodTrackState


def test_default_state_is_empty() -> None:
    s = PeriodTrackState()
    assert s.kind == TrackStateKind.EMPTY
    assert s.expected is None
    assert s.overdue_days == 0
    assert s.extension_count == 0
    assert s.waiting_event_id is None
    assert s.coke_start is None
    assert s.coke_day == 0
    assert s.coke_event_id is None
    assert s.closed_at is None
    assert s.closed_reason_code is None
    assert s.coke_total_days == 0
    assert s.closed_reason_ru == ""
    assert s.closed_reason_uz == ""


def test_waiting_period_state() -> None:
    s = PeriodTrackState(
        kind=TrackStateKind.WAITING_PERIOD,
        expected=date(2026, 4, 25),
        overdue_days=0,
        extension_count=2,
        waiting_event_id=7,
    )
    assert s.expected == date(2026, 4, 25)
    assert s.extension_count == 2


def test_state_is_frozen() -> None:
    s = PeriodTrackState()
    with pytest.raises(AttributeError):
        s.kind = TrackStateKind.WAITING_PERIOD  # type: ignore[misc]
```

- [ ] **Step 1.6: Run failing tests**

Run: `uv run pytest tests/potential/models/test_track_state.py -x -q`
Expected: FAIL (extra fields don't exist on the S2 stub).

- [ ] **Step 1.7: Replace `PeriodTrackState`**

Edit `potential/models/track_state.py`:

```python
"""Track state frozen dataclasses.

PeriodTrackState carries every field the renderer or the next handler needs.
AnalysisTrackState/OtherTrackState stay as S2 EMPTY-only stubs — S5/S6 fill
them out the same way S4 fills out PeriodTrackState here.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from potential.models.enums import TrackStateKind


@dataclass(frozen=True, slots=True)
class PeriodTrackState:
    kind: TrackStateKind = TrackStateKind.EMPTY

    # WAITING_PERIOD-only fields:
    expected: date | None = None
    overdue_days: int = 0
    extension_count: int = 0
    waiting_event_id: int | None = None

    # COKE_ACTIVE-only fields:
    coke_start: date | None = None
    coke_day: int = 0  # 1..21+; 21 = last day, 22+ = overdue / unconfirmed
    coke_event_id: int | None = None

    # CLOSED_* fields (success or negative):
    closed_at: date | None = None
    closed_reason_code: str | None = None
    coke_total_days: int = 0  # only when closed_reason_code is coke-related
    closed_reason_ru: str = ""
    closed_reason_uz: str = ""


@dataclass(frozen=True, slots=True)
class AnalysisTrackState:
    kind: TrackStateKind = TrackStateKind.EMPTY


@dataclass(frozen=True, slots=True)
class OtherTrackState:
    kind: TrackStateKind = TrackStateKind.EMPTY
```

- [ ] **Step 1.8: Confirm tests pass + nothing downstream broken yet**

Run: `uv run pytest tests/potential/models/ -x -q`
Expected: PASS. Then run the full quick suite — `compute_track_a` still returns the bare `EMPTY` state, so no caller breaks:

Run: `uv run pytest tests/call_bot/ tests/libs/ tests/potential/ -x -q`
Expected: PASS.

- [ ] **Step 1.9: Commit**

```bash
git add potential/models/enums.py potential/models/track_state.py tests/potential/models/
git commit -m "feat(s4): populate ReasonCode, drop COKE_CLOSED, expand PeriodTrackState

Track A needs the full state shape (waiting/coke active/closed).
Persisted enum changes are PM-1 — landed once before consumers wire."
```

---

## Task 2: Implement `compute_track_a` event fold

**Why second:** This is the spine of S4. Every renderer + every handler dispatcher reads from it. TDD: parametrize over the 8 main-card states + transitions; property-test the fold determinism.

**Files:**
- Modify: `potential/services/track_state/period.py`
- Modify: `tests/potential/services/track_state/test_period.py`
- Modify: `tests/strategies.py` — add `track_a_events` Hypothesis strategy.

- [ ] **Step 1.1: Write the failing scenario tests (chronological event-fold)**

Replace contents of `tests/potential/services/track_state/test_period.py`:

```python
"""Full coverage for compute_track_a (S4)."""

from __future__ import annotations

from datetime import date, datetime, timezone
from typing import Any

import pytest

from potential.models.candidate_event import CandidateEvent
from potential.models.enums import EventType, TrackStateKind
from potential.services.track_state.period import compute_track_a

UTC = timezone.utc


def _ev(
    event_id: int,
    event_type: EventType,
    payload: dict[str, Any],
    when: datetime,
    contact_id: int = 1,
) -> CandidateEvent:
    return CandidateEvent.model_validate(
        {
            "id": event_id,
            "contact_id": contact_id,
            "event_type": event_type.value,
            "payload": payload,
            "created_at": when,
            "created_by": 8600100901,
        },
    )


def test_empty_when_no_events() -> None:
    state = compute_track_a([], now=date(2026, 4, 25))
    assert state.kind == TrackStateKind.EMPTY


def test_empty_when_only_added_to_pipeline() -> None:
    e = _ev(
        1, EventType.ADDED_TO_PIPELINE,
        {"disposition": "wants_program"},
        datetime(2026, 4, 18, 10, tzinfo=UTC),
    )
    state = compute_track_a([e], now=date(2026, 4, 25))
    assert state.kind == TrackStateKind.EMPTY


def test_waiting_period_in_time() -> None:
    e = _ev(
        7, EventType.ACTION_SCHEDULED,
        {"kind": "period_waiting", "expected_date": "2026-04-25"},
        datetime(2026, 4, 18, 14, tzinfo=UTC),
    )
    state = compute_track_a([e], now=date(2026, 4, 18))
    assert state.kind == TrackStateKind.WAITING_PERIOD
    assert state.expected == date(2026, 4, 25)
    assert state.overdue_days == 0
    assert state.extension_count == 0
    assert state.waiting_event_id == 7


def test_waiting_period_overdue() -> None:
    e = _ev(
        7, EventType.ACTION_SCHEDULED,
        {"kind": "period_waiting", "expected_date": "2026-04-25"},
        datetime(2026, 4, 18, 14, tzinfo=UTC),
    )
    state = compute_track_a([e], now=date(2026, 4, 28))
    assert state.kind == TrackStateKind.WAITING_PERIOD
    assert state.overdue_days == 3
    assert state.expected == date(2026, 4, 25)
    assert state.waiting_event_id == 7


def test_waiting_period_extension_count() -> None:
    events = [
        _ev(
            7, EventType.ACTION_SCHEDULED,
            {"kind": "period_waiting", "expected_date": "2026-04-25"},
            datetime(2026, 4, 18, 14, tzinfo=UTC),
        ),
        _ev(
            10, EventType.ACTION_EXTENDED,
            {"previous_event_id": 7, "new_expected_date": "2026-04-28"},
            datetime(2026, 4, 24, 12, tzinfo=UTC),
        ),
        _ev(
            12, EventType.ACTION_EXTENDED,
            {"previous_event_id": 10, "new_expected_date": "2026-05-01"},
            datetime(2026, 4, 27, 9, tzinfo=UTC),
        ),
    ]
    state = compute_track_a(events, now=date(2026, 4, 27))
    assert state.kind == TrackStateKind.WAITING_PERIOD
    assert state.expected == date(2026, 5, 1)
    assert state.extension_count == 2
    assert state.waiting_event_id == 7  # original — for chain anchor


def test_coke_active_day_7() -> None:
    events = [
        _ev(
            7, EventType.ACTION_SCHEDULED,
            {"kind": "period_waiting", "expected_date": "2026-04-25"},
            datetime(2026, 4, 18, 14, tzinfo=UTC),
        ),
        _ev(
            8, EventType.ACTION_COMPLETED,
            {"previous_event_id": 7, "reason_code": "period_started"},
            datetime(2026, 4, 25, 9, tzinfo=UTC),
        ),
        _ev(
            9, EventType.ACTION_SCHEDULED,
            {"kind": "coke_course", "start_date": "2026-04-25"},
            datetime(2026, 4, 25, 9, tzinfo=UTC),
        ),
    ]
    state = compute_track_a(events, now=date(2026, 5, 1))
    assert state.kind == TrackStateKind.COKE_ACTIVE
    assert state.coke_start == date(2026, 4, 25)
    assert state.coke_day == 7
    assert state.coke_event_id == 9


def test_coke_active_day_21_last() -> None:
    events = [
        _ev(
            9, EventType.ACTION_SCHEDULED,
            {"kind": "coke_course", "start_date": "2026-04-25"},
            datetime(2026, 4, 25, 9, tzinfo=UTC),
        ),
    ]
    state = compute_track_a(events, now=date(2026, 5, 15))
    assert state.kind == TrackStateKind.COKE_ACTIVE
    assert state.coke_day == 21


def test_coke_active_day_22_overdue_unconfirmed() -> None:
    events = [
        _ev(
            9, EventType.ACTION_SCHEDULED,
            {"kind": "coke_course", "start_date": "2026-04-25"},
            datetime(2026, 4, 25, 9, tzinfo=UTC),
        ),
    ]
    state = compute_track_a(events, now=date(2026, 5, 17))
    assert state.kind == TrackStateKind.COKE_ACTIVE
    assert state.coke_day == 23


def test_closed_success_full_course() -> None:
    events = [
        _ev(
            9, EventType.ACTION_SCHEDULED,
            {"kind": "coke_course", "start_date": "2026-04-25"},
            datetime(2026, 4, 25, 9, tzinfo=UTC),
        ),
        _ev(
            30, EventType.ACTION_COMPLETED,
            {"previous_event_id": 9, "reason_code": "coke_course_finished"},
            datetime(2026, 5, 15, 11, tzinfo=UTC),
        ),
    ]
    state = compute_track_a(events, now=date(2026, 5, 16))
    assert state.kind == TrackStateKind.CLOSED_SUCCESS
    assert state.coke_start == date(2026, 4, 25)
    assert state.closed_at == date(2026, 5, 15)
    assert state.coke_total_days == 21
    assert state.closed_reason_code == "coke_course_finished"


def test_closed_success_partial_course() -> None:
    events = [
        _ev(
            9, EventType.ACTION_SCHEDULED,
            {"kind": "coke_course", "start_date": "2026-04-25"},
            datetime(2026, 4, 25, 9, tzinfo=UTC),
        ),
        _ev(
            22, EventType.ACTION_COMPLETED,
            {"previous_event_id": 9, "reason_code": "coke_course_finished"},
            datetime(2026, 5, 11, 11, tzinfo=UTC),
        ),
    ]
    state = compute_track_a(events, now=date(2026, 5, 12))
    assert state.kind == TrackStateKind.CLOSED_SUCCESS
    assert state.coke_total_days == 17


def test_closed_negative_stopped_coke() -> None:
    events = [
        _ev(
            9, EventType.ACTION_SCHEDULED,
            {"kind": "coke_course", "start_date": "2026-04-25"},
            datetime(2026, 4, 25, 9, tzinfo=UTC),
        ),
        _ev(
            14, EventType.ACTION_CANCELLED,
            {
                "previous_event_id": 9,
                "reason_code": "stopped_coke",
                "reason_ru": "побочки, тошнота",
                "reason_uz": "yon ta'sirlar, ko'ngil aynish",
                "original_lang": "ru",
                "normalized_by_llm": True,
            },
            datetime(2026, 4, 29, 14, tzinfo=UTC),
        ),
    ]
    state = compute_track_a(events, now=date(2026, 4, 30))
    assert state.kind == TrackStateKind.CLOSED_NEGATIVE
    assert state.closed_reason_code == "stopped_coke"
    assert state.coke_total_days == 5
    assert state.closed_reason_ru == "побочки, тошнота"
    assert state.closed_reason_uz == "yon ta'sirlar, ko'ngil aynish"


def test_closed_negative_period_cancelled() -> None:
    events = [
        _ev(
            7, EventType.ACTION_SCHEDULED,
            {"kind": "period_waiting", "expected_date": "2026-07-25"},
            datetime(2026, 7, 18, 14, tzinfo=UTC),
        ),
        _ev(
            13, EventType.ACTION_CANCELLED,
            {
                "previous_event_id": 7,
                "reason_code": "period_cancelled",
                "reason_ru": "ошибка цикла, месячные уже были",
                "reason_uz": "siklda xato, oylik allaqachon kelgan",
                "original_lang": "ru",
                "normalized_by_llm": True,
            },
            datetime(2026, 7, 27, 10, tzinfo=UTC),
        ),
    ]
    state = compute_track_a(events, now=date(2026, 7, 28))
    assert state.kind == TrackStateKind.CLOSED_NEGATIVE
    assert state.closed_reason_code == "period_cancelled"
    assert state.expected == date(2026, 7, 25)
    assert state.closed_at == date(2026, 7, 27)


def test_new_cycle_after_close_returns_to_empty_then_active() -> None:
    """A new period_waiting after CLOSED_* makes the new event the active one."""
    events = [
        _ev(
            9, EventType.ACTION_SCHEDULED,
            {"kind": "coke_course", "start_date": "2026-04-25"},
            datetime(2026, 4, 25, 9, tzinfo=UTC),
        ),
        _ev(
            30, EventType.ACTION_COMPLETED,
            {"previous_event_id": 9, "reason_code": "coke_course_finished"},
            datetime(2026, 5, 15, 11, tzinfo=UTC),
        ),
        _ev(
            55, EventType.ACTION_SCHEDULED,
            {"kind": "period_waiting", "expected_date": "2026-06-25"},
            datetime(2026, 6, 18, 14, tzinfo=UTC),
        ),
    ]
    state = compute_track_a(events, now=date(2026, 6, 18))
    assert state.kind == TrackStateKind.WAITING_PERIOD
    assert state.expected == date(2026, 6, 25)
    assert state.waiting_event_id == 55


def test_ignores_events_from_other_tracks() -> None:
    """Track B/C events MUST NOT influence Track A state."""
    events = [
        _ev(
            5, EventType.ACTION_SCHEDULED,
            {"kind": "analysis", "appointment_date": "2026-04-22"},
            datetime(2026, 4, 18, 10, tzinfo=UTC),
        ),
        _ev(
            6, EventType.ACTION_SCHEDULED,
            {"kind": "other", "end_date": "2026-04-30", "description": "x"},
            datetime(2026, 4, 18, 11, tzinfo=UTC),
        ),
    ]
    state = compute_track_a(events, now=date(2026, 4, 22))
    assert state.kind == TrackStateKind.EMPTY


def test_overdue_days_at_boundary_is_zero() -> None:
    """The day-of expected date is NOT overdue (boundary inclusive)."""
    e = _ev(
        7, EventType.ACTION_SCHEDULED,
        {"kind": "period_waiting", "expected_date": "2026-04-25"},
        datetime(2026, 4, 18, 14, tzinfo=UTC),
    )
    state = compute_track_a([e], now=date(2026, 4, 25))
    assert state.overdue_days == 0
```

- [ ] **Step 1.2: Run failing tests**

Run: `uv run pytest tests/potential/services/track_state/test_period.py -x -q`
Expected: 13/14 fail (the empty-list test passes against the S2 stub).

- [ ] **Step 1.3: Implement `compute_track_a`**

Replace `potential/services/track_state/period.py`:

```python
"""compute_track_a — pure event-sourcing fold for Track A (period + coke).

The fold processes events in chronological order (the order
`CandidateEventsRepository.get_for_contact` returns) and keeps only
Track A events. Returns a frozen `PeriodTrackState` carrying every
field the renderer or the next handler needs.

Rules (period-flow.md + main-card.md):
- Track A events:
  * ACTION_SCHEDULED with payload.kind == "period_waiting"  → opens / starts a waiting cycle
  * ACTION_SCHEDULED with payload.kind == "coke_course"     → opens an active coke cycle
  * ACTION_EXTENDED   referencing a Track A event           → bumps expected_date + extension_count
  * ACTION_COMPLETED  with reason_code in {period_started,
                            coke_course_finished}            → period_started transitions waiting → coke;
                                                                 coke_course_finished closes coke as success
  * ACTION_CANCELLED  with reason_code in {period_cancelled,
                            stopped_coke}                    → closes the cycle as negative
- Closed states stay until a new ACTION_SCHEDULED period_waiting / coke_course resets the cycle.
"""

from __future__ import annotations

from collections.abc import Iterable
from datetime import date
from typing import Any

import structlog

from potential.models.candidate_event import CandidateEvent
from potential.models.enums import EventType, ReasonCode, TrackStateKind
from potential.models.track_state import PeriodTrackState

logger = structlog.get_logger(__name__)

_TRACK_A_SCHEDULED_KINDS = frozenset({"period_waiting", "coke_course"})
_TRACK_A_REASON_CODES = frozenset({
    ReasonCode.PERIOD_STARTED.value,
    ReasonCode.COKE_COURSE_FINISHED.value,
    ReasonCode.PERIOD_CANCELLED.value,
    ReasonCode.STOPPED_COKE.value,
})


def _is_track_a(event: CandidateEvent) -> bool:
    p: dict[str, Any] = event.payload
    et = event.event_type
    if et == EventType.ACTION_SCHEDULED:
        return p.get("kind") in _TRACK_A_SCHEDULED_KINDS
    if et in (EventType.ACTION_COMPLETED, EventType.ACTION_CANCELLED):
        return p.get("reason_code") in _TRACK_A_REASON_CODES
    if et == EventType.ACTION_EXTENDED:
        # Extended events don't carry kind directly; they reference a previous
        # event_id. We let the fold handle it: only events that come AFTER an
        # active Track A scheduled event are considered. Filter here only those
        # whose previous_event_id matches an already-seen Track A event.
        return True  # post-filter below in fold
    return False


def compute_track_a(
    events: Iterable[CandidateEvent],
    *,
    now: date,
) -> PeriodTrackState:
    track_events = [e for e in events if _is_track_a(e)]
    if not track_events:
        return PeriodTrackState()

    # State variables tracked during the fold.
    state = PeriodTrackState()
    waiting_event_id: int | None = None
    waiting_chain_ids: set[int] = set()  # all event ids tied to current waiting chain
    coke_event_id: int | None = None
    coke_chain_ids: set[int] = set()
    extension_count = 0
    expected: date | None = None
    coke_start: date | None = None

    for ev in track_events:
        et = ev.event_type
        p = ev.payload

        if et == EventType.ACTION_SCHEDULED:
            kind = p.get("kind")
            if kind == "period_waiting":
                # New waiting cycle resets everything.
                waiting_event_id = ev.id
                waiting_chain_ids = {ev.id}
                coke_event_id = None
                coke_chain_ids = set()
                extension_count = 0
                expected = date.fromisoformat(str(p["expected_date"]))
                coke_start = None
                state = PeriodTrackState(
                    kind=TrackStateKind.WAITING_PERIOD,
                    expected=expected,
                    overdue_days=0,
                    extension_count=0,
                    waiting_event_id=waiting_event_id,
                )
            elif kind == "coke_course":
                coke_event_id = ev.id
                coke_chain_ids = {ev.id}
                coke_start = date.fromisoformat(str(p["start_date"]))
                state = PeriodTrackState(
                    kind=TrackStateKind.COKE_ACTIVE,
                    coke_start=coke_start,
                    coke_day=0,  # filled at end of fold
                    coke_event_id=coke_event_id,
                )

        elif et == EventType.ACTION_EXTENDED:
            prev = p.get("previous_event_id")
            if prev in waiting_chain_ids and expected is not None:
                extension_count += 1
                waiting_chain_ids.add(ev.id)
                expected = date.fromisoformat(str(p["new_expected_date"]))
                state = PeriodTrackState(
                    kind=TrackStateKind.WAITING_PERIOD,
                    expected=expected,
                    overdue_days=0,
                    extension_count=extension_count,
                    waiting_event_id=waiting_event_id,
                )
            # ACTION_EXTENDED for non-Track-A events is ignored silently.

        elif et == EventType.ACTION_COMPLETED:
            rc = p.get("reason_code")
            if rc == ReasonCode.PERIOD_STARTED.value and waiting_event_id is not None:
                # period_started closes waiting; coke_course event will follow.
                # We DO NOT emit CLOSED_SUCCESS here -- that's reserved for coke
                # finished. Just clear the waiting state; the next event in the
                # transaction will be ACTION_SCHEDULED coke_course.
                waiting_event_id = None
                waiting_chain_ids = set()
                expected = None
                extension_count = 0
                # Leave state as-is; the coke_course event below will overwrite.
                # If somehow only PERIOD_STARTED arrived (no coke event), we
                # fall through to EMPTY at the end.
                state = PeriodTrackState()  # transient -- will be overwritten
            elif rc == ReasonCode.COKE_COURSE_FINISHED.value and coke_event_id is not None:
                closed_at = ev.created_at.date()
                total_days = (closed_at - (coke_start or closed_at)).days + 1 if coke_start else 0
                state = PeriodTrackState(
                    kind=TrackStateKind.CLOSED_SUCCESS,
                    coke_start=coke_start,
                    closed_at=closed_at,
                    coke_total_days=total_days,
                    closed_reason_code=rc,
                )
                coke_event_id = None
                coke_chain_ids = set()

        elif et == EventType.ACTION_CANCELLED:
            rc = p.get("reason_code")
            reason_ru = str(p.get("reason_ru", p.get("reason", "")))
            reason_uz = str(p.get("reason_uz", p.get("reason", "")))
            if rc == ReasonCode.STOPPED_COKE.value and coke_event_id is not None:
                closed_at = ev.created_at.date()
                total_days = (
                    (closed_at - coke_start).days + 1 if coke_start else 0
                )
                state = PeriodTrackState(
                    kind=TrackStateKind.CLOSED_NEGATIVE,
                    coke_start=coke_start,
                    closed_at=closed_at,
                    coke_total_days=total_days,
                    closed_reason_code=rc,
                    closed_reason_ru=reason_ru,
                    closed_reason_uz=reason_uz,
                )
                coke_event_id = None
                coke_chain_ids = set()
            elif rc == ReasonCode.PERIOD_CANCELLED.value and waiting_event_id is not None:
                state = PeriodTrackState(
                    kind=TrackStateKind.CLOSED_NEGATIVE,
                    expected=expected,
                    closed_at=ev.created_at.date(),
                    closed_reason_code=rc,
                    closed_reason_ru=reason_ru,
                    closed_reason_uz=reason_uz,
                )
                waiting_event_id = None
                waiting_chain_ids = set()
                expected = None
                extension_count = 0

    # Post-fold: fill overdue_days for active waiting, coke_day for active coke.
    if state.kind == TrackStateKind.WAITING_PERIOD and state.expected is not None:
        overdue = max(0, (now - state.expected).days)
        if overdue != state.overdue_days:
            state = PeriodTrackState(
                kind=state.kind,
                expected=state.expected,
                overdue_days=overdue,
                extension_count=state.extension_count,
                waiting_event_id=state.waiting_event_id,
            )
    elif state.kind == TrackStateKind.COKE_ACTIVE and state.coke_start is not None:
        day = (now - state.coke_start).days + 1
        state = PeriodTrackState(
            kind=state.kind,
            coke_start=state.coke_start,
            coke_day=max(1, day),
            coke_event_id=state.coke_event_id,
        )

    return state
```

- [ ] **Step 1.4: Run scenario tests**

Run: `uv run pytest tests/potential/services/track_state/test_period.py -x -q`
Expected: PASS (14/14).

- [ ] **Step 1.5: Add Hypothesis property — fold determinism**

Append to `tests/potential/services/track_state/test_period.py`:

```python
from hypothesis import given, settings, strategies as st

_event_kind = st.sampled_from(["period_waiting", "coke_course"])


@st.composite
def _scheduled_event_pair(draw: st.DrawFn) -> CandidateEvent:
    eid = draw(st.integers(min_value=1, max_value=1_000_000))
    kind = draw(_event_kind)
    payload_date = draw(
        st.dates(min_value=date(2025, 1, 1), max_value=date(2027, 12, 31)),
    )
    payload = (
        {"kind": "period_waiting", "expected_date": payload_date.isoformat()}
        if kind == "period_waiting"
        else {"kind": "coke_course", "start_date": payload_date.isoformat()}
    )
    when = draw(
        st.datetimes(
            min_value=datetime(2025, 1, 1, tzinfo=UTC),
            max_value=datetime(2028, 1, 1, tzinfo=UTC),
            timezones=st.just(UTC),
        ),
    )
    return _ev(eid, EventType.ACTION_SCHEDULED, payload, when)


@settings(max_examples=100)
@given(events=st.lists(_scheduled_event_pair(), max_size=10))
def test_compute_track_a_is_deterministic(events: list[CandidateEvent]) -> None:
    """Same inputs -> same state, regardless of how many times we call it."""
    now = date(2026, 4, 25)
    s1 = compute_track_a(events, now=now)
    s2 = compute_track_a(events, now=now)
    assert s1 == s2


@settings(max_examples=50)
@given(events=st.lists(_scheduled_event_pair(), min_size=1, max_size=10))
def test_compute_track_a_kind_in_valid_subset(
    events: list[CandidateEvent],
) -> None:
    """Track A only ever returns one of the kinds it cares about."""
    now = date(2026, 4, 25)
    state = compute_track_a(events, now=now)
    assert state.kind in {
        TrackStateKind.EMPTY,
        TrackStateKind.WAITING_PERIOD,
        TrackStateKind.COKE_ACTIVE,
        TrackStateKind.CLOSED_SUCCESS,
        TrackStateKind.CLOSED_NEGATIVE,
    }
```

- [ ] **Step 1.6: Run property tests**

Run: `uv run pytest tests/potential/services/track_state/test_period.py -x -q`
Expected: PASS (16/16).

- [ ] **Step 1.7: Run full quick suite**

Run: `uv run pytest tests/call_bot/ tests/libs/ tests/potential/ -x -q`
Expected: PASS at baseline + new tests.

- [ ] **Step 1.8: Commit**

```bash
git add potential/services/track_state/period.py tests/potential/services/track_state/test_period.py
git commit -m "feat(s4): implement compute_track_a event fold

Replaces the S2 EMPTY-only stub with the full event-sourcing fold
covering empty/waiting_period/coke_active/closed_success/closed_negative
plus extension_count tracking and chain-aware ACTION_EXTENDED handling.
Hypothesis property: fold is deterministic + kind always in valid subset."
```

---

## Task 3: Extend `DatePickerFlow.OnSelected` signature with `entity_id`

**Why third:** S4 is the first real `DatePickerFlow` consumer. The S3 contract passes `(bot, telegram_id, thread_id, entry_msg_id, chosen_date)` to `on_selected`, but our Track A flows always need `contact_id` to write events. Reading from FSM `data` after `state.clear()` is unsafe (PM-S3-4 cleared it). We extend the contract once now, before any Track A handler depends on it. Independent of Tasks 1-3 — order can swap, but Tasks 4+ that consume DatePicker must happen after this one.

**Files:**
- Modify: `libs/flows/date_picker.py` — extend `OnSelected` type alias + `_on_calendar_step` body.
- Modify: `tests/libs/flows/test_date_picker.py` — update test asserts.
- Create: `tests/libs/flows/test_date_picker_entity_id.py` — regression test for the new arg.

- [ ] **Step 1.1: Read current implementation**

Read `libs/flows/date_picker.py` lines 30-60 (type aliases) and 124-152 (`_on_calendar_step`).
Expected: `OnSelected = Callable[[Bot, int, int, int, date], Awaitable[None]]`.

- [ ] **Step 1.2: Write the failing regression test**

Create `tests/libs/flows/test_date_picker_entity_id.py`:

```python
"""Regression test for Phase S4 Task 1: OnSelected receives entity_id."""

from __future__ import annotations

from datetime import date
from unittest.mock import AsyncMock

import pytest
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup

from libs.flows.date_picker import DatePickerConfig, create_date_picker_router
from tests.libs.flows.conftest import (  # type: ignore[import-not-found]
    make_fake_callback_query,
    make_flow_dp,
)


class _SG(StatesGroup):
    waiting_date = State()


@pytest.mark.asyncio
async def test_on_selected_receives_entity_id() -> None:
    captured: dict[str, object] = {}

    async def on_selected(
        bot, telegram_id, thread_id, entity_id, entry_msg_id, chosen,  # noqa: ANN001
    ):
        captured.update(
            telegram_id=telegram_id,
            thread_id=thread_id,
            entity_id=entity_id,
            entry_msg_id=entry_msg_id,
            chosen=chosen,
        )

    config = DatePickerConfig(
        states=_SG,
        entry_filter=lambda evt: True,  # type: ignore[arg-type]
        title_text=AsyncMock(return_value="x"),
        btn_cancel_label="Cancel",
        on_selected=on_selected,
        cancel_to=AsyncMock(),
    )

    dp, storage = make_flow_dp()
    dp.include_router(create_date_picker_router(config))
    fsm = FSMContext(
        storage=storage,
        key=storage.get_key(bot_id=1, chat_id=42, user_id=42, thread_id=0),
    )
    await fsm.set_state(_SG.waiting_date)
    await fsm.update_data(
        contact_id=12345,
        entry_thread_id=0,
        entry_msg_id=999,
    )

    cb = make_fake_callback_query(
        user_id=42, message_id=999, data="cal:DAY:2026:4:25",
    )
    await dp._propagate_event(  # type: ignore[attr-defined]
        update_type="callback_query", event=cb, fsm_storage=storage,
    )

    assert captured["entity_id"] == 12345
    assert captured["entry_msg_id"] == 999
    assert captured["chosen"] == date(2026, 4, 25)
```

- [ ] **Step 1.3: Run failing test**

Run: `uv run pytest tests/libs/flows/test_date_picker_entity_id.py -x -q`
Expected: FAIL with `TypeError: on_selected() takes ... positional arguments but 6 were given` (current signature is 5-arg).

- [ ] **Step 1.4: Update the type alias and body**

Edit `libs/flows/date_picker.py`:

```python
# OLD:
OnSelected = Callable[[Bot, int, int, int, date], Awaitable[None]]

# NEW:
OnSelected = Callable[[Bot, int, int, int, int, date], Awaitable[None]]
#                       bot   tid  thread entity entry chosen
#                                          _id   _msg  _date
```

In `_on_calendar_step`, before `state.clear()`, read entity_id:

```python
async def _on_calendar_step(
    cb: CallbackQuery,
    callback_data: SimpleCalendarCallback,
    state: FSMContext,
) -> None:
    assert cb.from_user is not None
    assert cb.bot is not None
    lang = _lang_var.get()
    calendar = _build_calendar(lang)
    selected, chosen_date = await calendar.process_selection(cb, callback_data)
    if not selected:
        return
    data = await state.get_data()
    entry_msg_id = int(data["entry_msg_id"])
    thread_id = int(data["entry_thread_id"])
    entity_id = int(data[config.entity_id_key])
    # PM-S3-4: clear BEFORE on_selected -- if the consumer's callback
    # fails, next entry starts with a clean FSM.
    await state.clear()
    await config.on_selected(
        cb.bot,
        cb.from_user.id,
        thread_id,
        entity_id,
        entry_msg_id,
        chosen_date,
    )
```

- [ ] **Step 1.5: Update existing date-picker tests**

Open `tests/libs/flows/test_date_picker.py`. Find every `on_selected` mock or function and add an `entity_id` positional arg between `thread_id` and `entry_msg_id`. Update assertions accordingly.

- [ ] **Step 1.6: Run all flows tests**

Run: `uv run pytest tests/libs/flows/ -x -q`
Expected: PASS (all 23 tests including the new regression).

- [ ] **Step 1.7: Run full test suite to confirm no S3 caller breakage**

Run: `uv run pytest tests/call_bot/ tests/libs/ tests/potential/ -x -q`
Expected: PASS at baseline.

- [ ] **Step 1.8: Commit**

```bash
git add libs/flows/date_picker.py tests/libs/flows/
git commit -m "feat(s4): extend DatePickerFlow.OnSelected with entity_id

S4 Track A flows need contact_id at on_selected time to write events.
Reading from FSM data after state.clear() is unsafe (PM-S3-4).
First real DatePicker consumer — extend contract now, before S4 starts."
```

---

## Task 4: Add Track A line builder + period templates

**Why now:** `compute_track_a` (Task 2) returns rich state, but renderers still print the empty placeholder. We need a single pure-function `build_track_a_line(state, lang)` so list rows AND main card AND tests all read the same source of truth. Templates collect every bilingual literal in one file.

**Files:**
- Create: `potential/features/potential_pipeline/templates/period_templates.py`
- Create: `potential/features/potential_pipeline/render/track_a_line.py`
- Create: `tests/potential/features/potential_pipeline/render/test_track_a_line.py`
- Modify: `potential/features/potential_pipeline/templates/__init__.py` (re-export)

- [ ] **Step 4.1: Create `period_templates.py` with HintTables**

```python
"""Bilingual templates + HintTables for Track A (period + coke)."""

from __future__ import annotations

from dataclasses import dataclass

from libs.common.time import business_today  # noqa: F401  (used by callers)
from libs.i18n import _t
from potential.common.hints import HintRule, HintTable


@dataclass(frozen=True, slots=True)
class PeriodMainLineTemplates:
    @staticmethod
    def empty() -> str:
        return _t(ru="⏳ Цикл/Коки — не назначено", uz="⏳ Sikl/Koki — tayinlanmagan")

    @staticmethod
    def waiting_in_time(*, expected_iso: str) -> str:
        return _t(
            ru=f"⏳ Ждём месячные до {expected_iso}",
            uz=f"⏳ Oylik kutilmoqda {expected_iso} gacha",
        )

    @staticmethod
    def waiting_overdue(*, overdue_days_word: str, expected_iso: str) -> str:
        return _t(
            ru=f"⏳⚠️ Задержка {overdue_days_word} (ждали к {expected_iso})",
            uz=f"⏳⚠️ Kechikish {overdue_days_word} ({expected_iso} kutilgan)",
        )

    @staticmethod
    def coke_active(*, day: int) -> str:
        return _t(
            ru=f"💊 Пьёт коки, день {day} из 21",
            uz=f"💊 Kokini ichmoqda, {day}/21 kun",
        )

    @staticmethod
    def coke_overdue(*, expected_end_iso: str) -> str:
        return _t(
            ru=f"💊⚠️ Курс окончен {expected_end_iso} — подтверди",
            uz=f"💊⚠️ Kurs {expected_end_iso} da tugagan — tasdiqlang",
        )

    @staticmethod
    def closed_success(
        *, start_iso: str, end_iso: str, days_word: str,
    ) -> str:
        return _t(
            ru=f"💊✅ Пила коки {start_iso}–{end_iso} ({days_word})",
            uz=f"💊✅ Kokini ichgan {start_iso}–{end_iso} ({days_word})",
        )

    @staticmethod
    def closed_stopped(
        *, start_iso: str, end_iso: str, days_word: str, reason: str,
    ) -> str:
        return _t(
            ru=(
                f"💊❌ Пила коки {start_iso}–{end_iso} ({days_word}, перестала)\n"
                f'   Причина: "{reason}"'
            ),
            uz=(
                f"💊❌ Kokini ichgan {start_iso}–{end_iso} ({days_word}, to'xtatgan)\n"
                f'   Sababi: "{reason}"'
            ),
        )

    @staticmethod
    def closed_period_cancelled(
        *, expected_iso: str, cancelled_iso: str, reason: str,
    ) -> str:
        return _t(
            ru=(
                f"⏳❌ Ждали месячные до {expected_iso} — отменили {cancelled_iso}\n"
                f'   Причина: "{reason}"'
            ),
            uz=(
                f"⏳❌ Oylik kutilgan edi {expected_iso} gacha — bekor qilindi {cancelled_iso}\n"
                f'   Sababi: "{reason}"'
            ),
        )


# --- Sub-card "Ждём месячные" ---


WAITING_HINTS_RU: HintTable = (
    HintRule(predicate=lambda d: d >= 3, template="💡 Осталось {n} дней"),
    HintRule(predicate=lambda d: 1 <= d <= 2, template="⏰ Осталось {n} дня"),
    HintRule(predicate=lambda d: d == 0, template="⏰ Сегодня ожидаем"),
    HintRule(predicate=lambda d: -3 <= d <= -1, template="⚠️ Задерживается на {n} дней — уточни"),
    HintRule(predicate=lambda d: d <= -4, template="🔴 Задержка {n} дней — что-то не так"),
)

WAITING_HINTS_UZ: HintTable = (
    HintRule(predicate=lambda d: d >= 3, template="💡 {n} kun qoldi"),
    HintRule(predicate=lambda d: 1 <= d <= 2, template="⏰ {n} kun qoldi"),
    HintRule(predicate=lambda d: d == 0, template="⏰ Bugun kutmoqdamiz"),
    HintRule(predicate=lambda d: -3 <= d <= -1, template="⚠️ {n} kun kechikmoqda — aniqlang"),
    HintRule(predicate=lambda d: d <= -4, template="🔴 Kechikish {n} kun — nimadir noto'g'ri"),
)


@dataclass(frozen=True, slots=True)
class PeriodWaitingTemplates:
    @staticmethod
    def header(*, expected_iso: str) -> str:
        return _t(
            ru=f"⏳ Ждём месячные до {expected_iso}",
            uz=f"⏳ Oylik kutilmoqda {expected_iso} gacha",
        )

    @staticmethod
    def header_with_extension(*, expected_iso: str, count_word: str) -> str:
        return _t(
            ru=f"⏳ Ждём месячные до {expected_iso} (перенесено {count_word})",
            uz=f"⏳ Oylik kutilmoqda {expected_iso} gacha (ko'chirildi {count_word})",
        )

    @staticmethod
    def picker_title() -> str:
        return _t(
            ru="⏳ Ждём месячные\n\nКогда должны прийти?",
            uz="⏳ Oylik kutilmoqda\n\nQachon kelishi kerak?",
        )

    @staticmethod
    def reschedule_title() -> str:
        return _t(
            ru="⏳ Перенести \"ждём месячные\"\n\nНовая дата:",
            uz="⏳ \"Oylik kutilmoqda\" ni ko'chirish\n\nYangi sana:",
        )

    @staticmethod
    def btn_start_coke() -> str:
        return _t(ru="💊 Пьёт коки", uz="💊 Kokini ichmoqda")

    @staticmethod
    def btn_reschedule() -> str:
        return _t(ru="📅 Перенести", uz="📅 Ko'chirish")

    @staticmethod
    def btn_cancel_action() -> str:
        return _t(ru="❌ Отменить", uz="❌ Bekor qilish")

    @staticmethod
    def btn_back() -> str:
        return _t(ru="◀ Назад", uz="◀ Orqaga")

    @staticmethod
    def btn_cancel_step() -> str:
        return _t(ru="◀ Отмена", uz="◀ Bekor qilish")


# --- Sub-card "Пьёт коки" ---


COKE_HINTS_RU: HintTable = (
    HintRule(predicate=lambda d: 1 <= d <= 20, template="💡 День {n} из 21"),
    HintRule(predicate=lambda d: d == 21, template="✅ Сегодня последний день"),
    HintRule(predicate=lambda d: d >= 22, template="🔴 Курс закончился — подтверди"),
)

COKE_HINTS_UZ: HintTable = (
    HintRule(predicate=lambda d: 1 <= d <= 20, template="💡 {n}/21 kun"),
    HintRule(predicate=lambda d: d == 21, template="✅ Bugun oxirgi kun"),
    HintRule(predicate=lambda d: d >= 22, template="🔴 Kurs tugagan — tasdiqlang"),
)


@dataclass(frozen=True, slots=True)
class CokeActiveTemplates:
    @staticmethod
    def header(*, start_iso: str) -> str:
        return _t(
            ru=f"💊 Пьёт коки с {start_iso}",
            uz=f"💊 Kokini ichmoqda {start_iso} dan",
        )

    @staticmethod
    def picker_title() -> str:
        return _t(
            ru="💊 Начала пить коки\nВ какой день начала?",
            uz="💊 Kokini ichishni boshladi\nQaysi kunda boshladi?",
        )

    @staticmethod
    def btn_finish() -> str:
        return _t(ru="✅ Закончила курс", uz="✅ Kursni tugatdi")

    @staticmethod
    def btn_stop() -> str:
        return _t(ru="❌ Перестала пить", uz="❌ Ichishni to'xtatdi")

    @staticmethod
    def btn_back() -> str:
        return _t(ru="◀ Назад", uz="◀ Orqaga")


# --- Period cancel flow texts ---


@dataclass(frozen=True, slots=True)
class PeriodCancelTemplates:
    @staticmethod
    def prompt() -> str:
        return _t(
            ru="❌ Отменить \"ждём месячные\"\n\nНапиши причину",
            uz="❌ \"Oylik kutilmoqda\" ni bekor qilish\n\nSababini yozing",
        )

    @staticmethod
    def confirm(*, original: str, normalized: str) -> str:
        return _t(
            ru=(
                "❌ Отменить \"ждём месячные\"\n\n"
                f"Ты написала: {original}\n"
                f"Исправил: {normalized}\n\n"
                "Так правильно?"
            ),
            uz=(
                "❌ \"Oylik kutilmoqda\" ni bekor qilish\n\n"
                f"Yozdingiz: {original}\n"
                f"To'g'irladim: {normalized}\n\n"
                "Shunday to'g'rimi?"
            ),
        )

    @staticmethod
    def llm_failed(*, original: str) -> str:
        return _t(
            ru=(
                "❌ Отменить \"ждём месячные\"\n\n"
                f"Твой текст: \"{original}\"\n\n"
                "⚠️ Не получилось обработать автоматически — проверь и подтверди."
            ),
            uz=(
                "❌ \"Oylik kutilmoqda\" ni bekor qilish\n\n"
                f"Matningiz: \"{original}\"\n\n"
                "⚠️ Avtomatik qayta ishlab bo'lmadi — tekshiring va tasdiqlang."
            ),
        )

    @staticmethod
    def manual_prompt() -> str:
        return _t(
            ru="❌ Отменить \"ждём месячные\"\n\nНапиши своими словами как правильно",
            uz="❌ \"Oylik kutilmoqda\" ni bekor qilish\n\nO'z so'zlaringiz bilan to'g'ri yozing",
        )

    @staticmethod
    def btn_save() -> str:
        return _t(ru="✅ Сохранить", uz="✅ Saqlash")

    @staticmethod
    def btn_edit() -> str:
        return _t(ru="✏️ Исправить", uz="✏️ To'g'irlash")

    @staticmethod
    def btn_cancel() -> str:
        return _t(ru="◀ Отмена", uz="◀ Bekor qilish")


# --- Coke stop flow texts ---


@dataclass(frozen=True, slots=True)
class CokeStopTemplates:
    @staticmethod
    def prompt() -> str:
        return _t(
            ru="❌ Перестала пить коки\n\nНапиши причину",
            uz="❌ Kokini ichishni to'xtatdi\n\nSababini yozing",
        )

    @staticmethod
    def confirm(*, original: str, normalized: str) -> str:
        return _t(
            ru=(
                "❌ Перестала пить коки\n\n"
                f"Ты написала: {original}\n"
                f"Исправил: {normalized}\n\n"
                "Так правильно?"
            ),
            uz=(
                "❌ Kokini ichishni to'xtatdi\n\n"
                f"Yozdingiz: {original}\n"
                f"To'g'irladim: {normalized}\n\n"
                "Shunday to'g'rimi?"
            ),
        )

    @staticmethod
    def llm_failed(*, original: str) -> str:
        return _t(
            ru=(
                "❌ Перестала пить коки\n\n"
                f"Твой текст: \"{original}\"\n\n"
                "⚠️ Не получилось обработать автоматически — проверь и подтверди."
            ),
            uz=(
                "❌ Kokini ichishni to'xtatdi\n\n"
                f"Matningiz: \"{original}\"\n\n"
                "⚠️ Avtomatik qayta ishlab bo'lmadi — tekshiring va tasdiqlang."
            ),
        )

    @staticmethod
    def manual_prompt() -> str:
        return _t(
            ru="❌ Перестала пить коки\n\nНапиши своими словами как правильно",
            uz="❌ Kokini ichishni to'xtatdi\n\nO'z so'zlaringiz bilan to'g'ri yozing",
        )

    @staticmethod
    def btn_save() -> str:
        return _t(ru="✅ Сохранить", uz="✅ Saqlash")

    @staticmethod
    def btn_edit() -> str:
        return _t(ru="✏️ Исправить", uz="✏️ To'g'irlash")

    @staticmethod
    def btn_cancel() -> str:
        return _t(ru="◀ Отмена", uz="◀ Bekor qilish")
```

- [ ] **Step 4.2: Add UZ-branch test for templates (mandatory per `.claude/rules/templates.md §11`)**

Create `tests/potential/features/potential_pipeline/templates/test_period_templates.py`:

```python
from __future__ import annotations

import pytest

from libs.i18n import _lang_var
from potential.features.potential_pipeline.templates.period_templates import (
    CokeActiveTemplates,
    CokeStopTemplates,
    PeriodCancelTemplates,
    PeriodMainLineTemplates,
    PeriodWaitingTemplates,
)


@pytest.fixture
def uz_lang():
    token = _lang_var.set("uz")
    try:
        yield
    finally:
        _lang_var.reset(token)


def test_main_line_empty_uz(uz_lang) -> None:
    assert "tayinlanmagan" in PeriodMainLineTemplates.empty()


def test_main_line_waiting_uz(uz_lang) -> None:
    assert "Oylik kutilmoqda" in PeriodMainLineTemplates.waiting_in_time(
        expected_iso="25.04.2026",
    )


def test_waiting_picker_title_uz(uz_lang) -> None:
    assert "Qachon" in PeriodWaitingTemplates.picker_title()


def test_coke_active_uz(uz_lang) -> None:
    assert "Kokini ichmoqda" in CokeActiveTemplates.header(start_iso="25.04.2026")


def test_period_cancel_prompt_uz(uz_lang) -> None:
    assert "bekor qilish" in PeriodCancelTemplates.prompt().lower()


def test_coke_stop_prompt_uz(uz_lang) -> None:
    assert "to'xtatdi" in CokeStopTemplates.prompt().lower()
```

- [ ] **Step 4.3: Run template tests**

Run: `uv run pytest tests/potential/features/potential_pipeline/templates/test_period_templates.py -x -q`
Expected: PASS (6/6).

- [ ] **Step 4.4: Write the failing `track_a_line` test**

Create `tests/potential/features/potential_pipeline/render/test_track_a_line.py`:

```python
"""Snapshot all 8 main-card states bilingual (16 cases total)."""

from __future__ import annotations

from datetime import date

import pytest

from libs.i18n import _lang_var
from potential.features.potential_pipeline.render.track_a_line import (
    build_track_a_line,
)
from potential.models.enums import ReasonCode, TrackStateKind
from potential.models.track_state import PeriodTrackState


@pytest.fixture
def ru_lang():
    token = _lang_var.set("ru")
    try:
        yield
    finally:
        _lang_var.reset(token)


@pytest.fixture
def uz_lang():
    token = _lang_var.set("uz")
    try:
        yield
    finally:
        _lang_var.reset(token)


def test_empty_ru(ru_lang) -> None:
    line = build_track_a_line(PeriodTrackState())
    assert line == "⏳ Цикл/Коки — не назначено"


def test_empty_uz(uz_lang) -> None:
    line = build_track_a_line(PeriodTrackState())
    assert "tayinlanmagan" in line


def test_waiting_in_time_ru(ru_lang) -> None:
    state = PeriodTrackState(
        kind=TrackStateKind.WAITING_PERIOD,
        expected=date(2026, 4, 25),
    )
    assert build_track_a_line(state) == "⏳ Ждём месячные до 25.04.2026"


def test_waiting_overdue_ru(ru_lang) -> None:
    state = PeriodTrackState(
        kind=TrackStateKind.WAITING_PERIOD,
        expected=date(2026, 4, 25),
        overdue_days=3,
    )
    assert "⏳⚠️ Задержка 3 дня" in build_track_a_line(state)


def test_coke_day_7_ru(ru_lang) -> None:
    state = PeriodTrackState(
        kind=TrackStateKind.COKE_ACTIVE,
        coke_start=date(2026, 4, 25),
        coke_day=7,
    )
    assert build_track_a_line(state) == "💊 Пьёт коки, день 7 из 21"


def test_coke_day_21_ru(ru_lang) -> None:
    state = PeriodTrackState(
        kind=TrackStateKind.COKE_ACTIVE,
        coke_start=date(2026, 4, 25),
        coke_day=21,
    )
    assert build_track_a_line(state) == "💊 Пьёт коки, день 21 из 21"


def test_coke_overdue_ru(ru_lang) -> None:
    state = PeriodTrackState(
        kind=TrackStateKind.COKE_ACTIVE,
        coke_start=date(2026, 4, 25),
        coke_day=23,
    )
    line = build_track_a_line(state)
    assert "💊⚠️ Курс окончен 15.05.2026" in line


def test_closed_success_full_ru(ru_lang) -> None:
    state = PeriodTrackState(
        kind=TrackStateKind.CLOSED_SUCCESS,
        coke_start=date(2026, 4, 25),
        closed_at=date(2026, 5, 15),
        coke_total_days=21,
        closed_reason_code=ReasonCode.COKE_COURSE_FINISHED.value,
    )
    assert "💊✅ Пила коки 25.04.2026–15.05.2026 (21 день)" in build_track_a_line(state)


def test_closed_success_partial_ru(ru_lang) -> None:
    state = PeriodTrackState(
        kind=TrackStateKind.CLOSED_SUCCESS,
        coke_start=date(2026, 4, 25),
        closed_at=date(2026, 5, 11),
        coke_total_days=17,
        closed_reason_code=ReasonCode.COKE_COURSE_FINISHED.value,
    )
    assert "(17 дней)" in build_track_a_line(state)


def test_closed_negative_stopped_ru(ru_lang) -> None:
    state = PeriodTrackState(
        kind=TrackStateKind.CLOSED_NEGATIVE,
        coke_start=date(2026, 4, 25),
        closed_at=date(2026, 4, 29),
        coke_total_days=5,
        closed_reason_code=ReasonCode.STOPPED_COKE.value,
        closed_reason_ru="побочки, тошнота",
        closed_reason_uz="yon ta'sirlar",
    )
    line = build_track_a_line(state)
    assert "💊❌ Пила коки 25.04.2026–29.04.2026 (5 дней, перестала)" in line
    assert "побочки" in line


def test_closed_negative_period_cancelled_ru(ru_lang) -> None:
    state = PeriodTrackState(
        kind=TrackStateKind.CLOSED_NEGATIVE,
        expected=date(2026, 7, 25),
        closed_at=date(2026, 7, 27),
        closed_reason_code=ReasonCode.PERIOD_CANCELLED.value,
        closed_reason_ru="ошибка цикла",
        closed_reason_uz="siklda xato",
    )
    line = build_track_a_line(state)
    assert "⏳❌ Ждали месячные до 25.07.2026 — отменили 27.07.2026" in line
    assert "ошибка цикла" in line


def test_closed_negative_stopped_uz(uz_lang) -> None:
    state = PeriodTrackState(
        kind=TrackStateKind.CLOSED_NEGATIVE,
        coke_start=date(2026, 4, 25),
        closed_at=date(2026, 4, 29),
        coke_total_days=5,
        closed_reason_code=ReasonCode.STOPPED_COKE.value,
        closed_reason_ru="побочки",
        closed_reason_uz="yon ta'sirlar",
    )
    line = build_track_a_line(state)
    assert "to'xtatgan" in line
    assert "yon ta'sirlar" in line
```

- [ ] **Step 4.5: Run failing tests**

Run: `uv run pytest tests/potential/features/potential_pipeline/render/test_track_a_line.py -x -q`
Expected: FAIL — module not found.

- [ ] **Step 4.6: Implement `track_a_line.py`**

Create `potential/features/potential_pipeline/render/track_a_line.py`:

```python
"""Pure formatter for the main-card Track A row.

Reused by:
- `render/main_card.py::_build_mode_body` (Режим 1 main card)
- `render/formatting.py::format_candidate_state_lines` (list rows)
- `tests/potential/features/potential_pipeline/render/test_track_a_line.py`

The function takes a `PeriodTrackState` (the result of `compute_track_a`)
and returns a single-line (or two-line for closed-with-reason) bilingual
string. Reads `_lang_var` ContextVar; never mutates anything.
"""

from __future__ import annotations

from libs.i18n import _lang_var, _plural_ru, _plural_uz
from potential.features.potential_pipeline.templates.period_templates import (
    PeriodMainLineTemplates,
)
from potential.models.enums import ReasonCode, TrackStateKind
from potential.models.track_state import PeriodTrackState

_DD_MM_YYYY = "%d.%m.%Y"


def _fmt_date(d) -> str:
    return d.strftime(_DD_MM_YYYY)


def _days_word(n: int) -> str:
    lang = _lang_var.get()
    if lang == "uz":
        return _plural_uz(n, "kun", "kun", "kun")
    return _plural_ru(n, "день", "дня", "дней")


def build_track_a_line(state: PeriodTrackState) -> str:
    """Return the single-line (or 2-line) Track A status for the main card."""
    if state.kind == TrackStateKind.EMPTY:
        return PeriodMainLineTemplates.empty()

    if state.kind == TrackStateKind.WAITING_PERIOD:
        assert state.expected is not None
        if state.overdue_days <= 0:
            return PeriodMainLineTemplates.waiting_in_time(
                expected_iso=_fmt_date(state.expected),
            )
        return PeriodMainLineTemplates.waiting_overdue(
            overdue_days_word=f"{state.overdue_days} {_days_word(state.overdue_days)}",
            expected_iso=_fmt_date(state.expected),
        )

    if state.kind == TrackStateKind.COKE_ACTIVE:
        assert state.coke_start is not None
        if 1 <= state.coke_day <= 21:
            return PeriodMainLineTemplates.coke_active(day=state.coke_day)
        # 22+ overdue: end day = start + 20 (= calendar day 21).
        from datetime import timedelta

        end_iso = _fmt_date(state.coke_start + timedelta(days=20))
        return PeriodMainLineTemplates.coke_overdue(expected_end_iso=end_iso)

    if state.kind == TrackStateKind.CLOSED_SUCCESS:
        assert state.coke_start is not None and state.closed_at is not None
        return PeriodMainLineTemplates.closed_success(
            start_iso=_fmt_date(state.coke_start),
            end_iso=_fmt_date(state.closed_at),
            days_word=f"{state.coke_total_days} {_days_word(state.coke_total_days)}",
        )

    if state.kind == TrackStateKind.CLOSED_NEGATIVE:
        lang = _lang_var.get()
        reason = state.closed_reason_uz if lang == "uz" else state.closed_reason_ru
        if state.closed_reason_code == ReasonCode.STOPPED_COKE.value:
            assert state.coke_start is not None and state.closed_at is not None
            return PeriodMainLineTemplates.closed_stopped(
                start_iso=_fmt_date(state.coke_start),
                end_iso=_fmt_date(state.closed_at),
                days_word=f"{state.coke_total_days} {_days_word(state.coke_total_days)}",
                reason=reason,
            )
        if state.closed_reason_code == ReasonCode.PERIOD_CANCELLED.value:
            assert state.expected is not None and state.closed_at is not None
            return PeriodMainLineTemplates.closed_period_cancelled(
                expected_iso=_fmt_date(state.expected),
                cancelled_iso=_fmt_date(state.closed_at),
                reason=reason,
            )

    # Unknown — fall back to empty placeholder. Should be unreachable per
    # compute_track_a's exhaustive kind set; defensive default keeps the UI
    # rendering instead of crashing the message.
    return PeriodMainLineTemplates.empty()
```

- [ ] **Step 4.7: Run track_a_line tests**

Run: `uv run pytest tests/potential/features/potential_pipeline/render/test_track_a_line.py -x -q`
Expected: PASS (12/12).

- [ ] **Step 4.8: Wire into main card renderer**

Modify `potential/features/potential_pipeline/render/main_card.py`. Replace the body of `_build_mode_body`'s Normal/Other_Active branch (lines currently returning `track_a_empty()` + `track_b_empty()`):

```python
def _build_mode_body(card: PotentialCardData) -> str:
    if card.mode == CardMode.IN_PROGRAM and card.final is not None:
        return MainCardTemplates.mode_in_program_banner(
            at_iso=card.final.at.isoformat(),
        )
    if card.mode == CardMode.REJECTED:
        at = card.final.at.isoformat() if card.final else ""
        reason = (card.final.reason if card.final else "") or ""
        return MainCardTemplates.mode_rejected_banner(at_iso=at, reason=reason)
    if card.mode == CardMode.NOT_JOINED:
        at = card.final.at.isoformat() if card.final else ""
        reason = (card.final.reason if card.final else "") or ""
        return MainCardTemplates.mode_not_joined_banner(at_iso=at, reason=reason)
    # NORMAL / OTHER_ACTIVE: render track A line + track B placeholder.
    # S5 will replace track_b_empty() with build_track_b_line(card.track_b).
    from potential.features.potential_pipeline.render.track_a_line import (
        build_track_a_line,
    )
    return "\n".join(
        [build_track_a_line(card.track_a), MainCardTemplates.track_b_empty()],
    )
```

- [ ] **Step 4.9: Wire into list-row formatter**

Modify `potential/features/potential_pipeline/render/formatting.py::format_candidate_state_lines`. Replace the Track A placeholder branch with `build_track_a_line(row.track_a)`. (Inspect the file to confirm `CandidateRow` carries a `track_a: PeriodTrackState` field — added in S2.)

- [ ] **Step 4.10: Run full quick suite**

Run: `uv run pytest tests/call_bot/ tests/libs/ tests/potential/ -x -q`
Expected: PASS. The S2 main-card test snapshot will need updating in this step IF it asserted the literal "⏳ Цикл/Коки — не назначено" string; in that case adjust the assertion to use `PeriodMainLineTemplates.empty()` so it stays in sync.

- [ ] **Step 4.11: Commit**

```bash
git add potential/features/potential_pipeline/render/track_a_line.py \
        potential/features/potential_pipeline/render/main_card.py \
        potential/features/potential_pipeline/render/formatting.py \
        potential/features/potential_pipeline/templates/period_templates.py \
        potential/features/potential_pipeline/templates/__init__.py \
        tests/potential/features/potential_pipeline/render/test_track_a_line.py \
        tests/potential/features/potential_pipeline/templates/test_period_templates.py
git commit -m "feat(s4): render Track A line on main card + list rows

build_track_a_line is the single source of truth for the 8 spec states
in main-card.md §\"Все состояния трека А\". Bilingual via _t(ru, uz);
HintTables for waiting + coke move into period_templates.py."
```

---

## Task 5: Add `PeriodSubAction` callback class + Track A button labels

**Why now:** Sub-card renderers (Task 6) need callback_data identifiers; handlers (Task 8+) need filterable types. One CallbackData class covers all 7 sub-card buttons; max packed bytes ≤22 (well under the 64-byte limit).

**Files:**
- Modify: `potential/features/potential_pipeline/callbacks.py`
- Create: `tests/potential/features/potential_pipeline/test_callbacks_period.py`

- [ ] **Step 5.1: Write failing test**

Create `tests/potential/features/potential_pipeline/test_callbacks_period.py`:

```python
"""Phase S4 callback data invariants — packed bytes within 64-byte limit."""

from __future__ import annotations

from potential.features.potential_pipeline.callbacks import (
    PeriodSub,
    PeriodSubAction,
)


def test_all_period_sub_actions_pack_under_limit() -> None:
    for action in PeriodSubAction:
        cb = PeriodSub(action=action)
        packed = cb.pack()
        assert len(packed.encode("utf-8")) <= 64, (action, packed)


def test_period_sub_action_members_complete() -> None:
    expected = {
        "waiting_back",
        "waiting_reschedule",
        "waiting_cancel",
        "waiting_start_coke",
        "coke_back",
        "coke_finish",
        "coke_stop",
    }
    assert {a.value for a in PeriodSubAction} == expected
```

- [ ] **Step 5.2: Run failing test**

Run: `uv run pytest tests/potential/features/potential_pipeline/test_callbacks_period.py -x -q`
Expected: FAIL — `PeriodSub` not defined.

- [ ] **Step 5.3: Add to `callbacks.py`**

Append to `potential/features/potential_pipeline/callbacks.py`:

```python
class PeriodSubAction(StrEnum):
    """Sub-card actions for Track A. Persisted in callback_data only;
    NOT in DB, so renames are safe (no PM-1 implication)."""

    WAITING_BACK = "waiting_back"
    WAITING_RESCHEDULE = "waiting_reschedule"
    WAITING_CANCEL = "waiting_cancel"
    WAITING_START_COKE = "waiting_start_coke"
    COKE_BACK = "coke_back"
    COKE_FINISH = "coke_finish"
    COKE_STOP = "coke_stop"


class PeriodSub(CallbackData, prefix="psub"):
    """Click on a Track A sub-card button. contact_id read from FSM data."""

    action: PeriodSubAction
```

- [ ] **Step 5.4: Confirm tests pass**

Run: `uv run pytest tests/potential/features/potential_pipeline/test_callbacks_period.py -x -q`
Expected: PASS.

- [ ] **Step 5.5: Commit**

```bash
git add potential/features/potential_pipeline/callbacks.py \
        tests/potential/features/potential_pipeline/test_callbacks_period.py
git commit -m "feat(s4): add PeriodSub callback data + 7 sub-card actions"
```

---

## Task 6: Sub-card renderers (sub_period.py + sub_coke.py)

**Why now:** With state, line builder, callbacks all in place, we can paint the sub-cards. Each is a separate render module mirroring `render/main_card.py` style: pure builders + `render_sub_*` async edit + `fire_and_forget_sub_*_render` with own `_pending` set.

**Files:**
- Create: `potential/features/potential_pipeline/render/sub_period.py`
- Create: `potential/features/potential_pipeline/render/sub_coke.py`
- Create: `tests/potential/features/potential_pipeline/render/test_sub_period.py`
- Create: `tests/potential/features/potential_pipeline/render/test_sub_coke.py`

- [ ] **Step 6.1: Failing test for sub_period**

Create `tests/potential/features/potential_pipeline/render/test_sub_period.py`:

```python
"""Sub-card "Ждём месячные" — text + keyboard structure."""

from __future__ import annotations

from datetime import date

import pytest

from libs.i18n import _lang_var
from potential.features.potential_pipeline.render.sub_period import (
    build_sub_period_keyboard,
    build_sub_period_text,
)
from potential.models.candidate_event import CandidateEvent  # noqa: F401  (typing context)
from potential.models.contact import Contact  # type: ignore[import-not-found]


def _state_in_time():
    from potential.models.enums import TrackStateKind
    from potential.models.track_state import PeriodTrackState

    return PeriodTrackState(
        kind=TrackStateKind.WAITING_PERIOD,
        expected=date(2026, 4, 25),
        overdue_days=0,
        extension_count=0,
        waiting_event_id=7,
    )


def _state_overdue():
    from potential.models.enums import TrackStateKind
    from potential.models.track_state import PeriodTrackState

    return PeriodTrackState(
        kind=TrackStateKind.WAITING_PERIOD,
        expected=date(2026, 4, 25),
        overdue_days=3,
        waiting_event_id=7,
    )


def _state_extended():
    from potential.models.enums import TrackStateKind
    from potential.models.track_state import PeriodTrackState

    return PeriodTrackState(
        kind=TrackStateKind.WAITING_PERIOD,
        expected=date(2026, 4, 28),
        extension_count=1,
        waiting_event_id=7,
    )


def _make_contact(name: str = "Mukhabbathon Abdurakhmanova"):
    from datetime import datetime, timezone

    return Contact.model_validate(
        {
            "id": 42,
            "name": name,
            "city": "Ташкент",
            "age": 27,
            "height": 168,
            "weight": 55,
            "blood_type": "II+",
            "children_count": 2,
            "cesarean_count": 1,
            "status": "hot",
            "assigned_to": 8600100901,
            "available_from": None,
            "in_program_at": None,
            "archived_at": None,
            "rejected_at": None,
            "pipeline_added_at": datetime(2026, 4, 18, tzinfo=timezone.utc),
            "created_at": datetime(2026, 4, 18, tzinfo=timezone.utc),
            "updated_at": datetime(2026, 4, 18, tzinfo=timezone.utc),
            "disposition": "wants_program",
        },
    )


@pytest.fixture
def ru():
    t = _lang_var.set("ru")
    try:
        yield
    finally:
        _lang_var.reset(t)


@pytest.fixture
def uz():
    t = _lang_var.set("uz")
    try:
        yield
    finally:
        _lang_var.reset(t)


def test_text_in_time_ru(ru) -> None:
    text = build_sub_period_text(
        contact=_make_contact(), state=_state_in_time(), now=date(2026, 4, 18),
    )
    assert "👩 Mukhabbathon Abdurakhmanova" in text
    assert "⏳ Ждём месячные до 25.04.2026" in text
    assert "💡 Осталось 7 дней" in text


def test_text_overdue_ru(ru) -> None:
    text = build_sub_period_text(
        contact=_make_contact(), state=_state_overdue(), now=date(2026, 4, 28),
    )
    assert "Задерживается на 3 дней — уточни" in text


def test_text_extended_ru(ru) -> None:
    text = build_sub_period_text(
        contact=_make_contact(), state=_state_extended(), now=date(2026, 4, 25),
    )
    assert "(перенесено 1 раз)" in text


def test_keyboard_has_three_rows(ru) -> None:
    kb = build_sub_period_keyboard()
    # 3 action rows + 1 back row
    assert len(kb.inline_keyboard) == 4
    labels = [b.text for row in kb.inline_keyboard for b in row]
    assert "💊 Пьёт коки" in labels
    assert "📅 Перенести" in labels
    assert "❌ Отменить" in labels
    assert "◀ Назад" in labels


def test_text_in_time_uz(uz) -> None:
    text = build_sub_period_text(
        contact=_make_contact(), state=_state_in_time(), now=date(2026, 4, 18),
    )
    assert "Oylik kutilmoqda" in text
    assert "kun qoldi" in text
```

- [ ] **Step 6.2: Run failing test**

Run: `uv run pytest tests/potential/features/potential_pipeline/render/test_sub_period.py -x -q`
Expected: FAIL — module not found.

- [ ] **Step 6.3: Implement `sub_period.py`**

Create `potential/features/potential_pipeline/render/sub_period.py`:

```python
"""Sub-card "Ждём месячные" — text + keyboard + edit + fire-and-forget."""

from __future__ import annotations

import asyncio
from datetime import date

import structlog
from aiogram import Bot
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from call_bot.models.contact import Contact
from libs.common.time import business_today
from libs.i18n import _lang_var, _plural_ru, _plural_uz
from libs.telegram.edit_message import edit_message
from potential.common.hints import compute_hint
from potential.features.potential_pipeline.callbacks import (
    PeriodSub,
    PeriodSubAction,
)
from potential.features.potential_pipeline.templates.period_templates import (
    PeriodWaitingTemplates,
    WAITING_HINTS_RU,
    WAITING_HINTS_UZ,
)
from potential.models.track_state import PeriodTrackState

logger = structlog.get_logger(__name__)

_DD_MM_YYYY = "%d.%m.%Y"


def _hint(state: PeriodTrackState, now: date) -> str:
    assert state.expected is not None
    days_diff = (state.expected - now).days
    table = WAITING_HINTS_UZ if _lang_var.get() == "uz" else WAITING_HINTS_RU
    return compute_hint(days_diff, table)


def _ext_word(count: int) -> str:
    if _lang_var.get() == "uz":
        return f"{count} marta"
    return f"{count} {_plural_ru(count, 'раз', 'раза', 'раз')}"


def build_sub_period_text(
    *, contact: Contact, state: PeriodTrackState, now: date,
) -> str:
    assert state.expected is not None
    expected_iso = state.expected.strftime(_DD_MM_YYYY)
    if state.extension_count > 0:
        header = PeriodWaitingTemplates.header_with_extension(
            expected_iso=expected_iso,
            count_word=_ext_word(state.extension_count),
        )
    else:
        header = PeriodWaitingTemplates.header(expected_iso=expected_iso)
    hint = _hint(state, now)
    return f"👩 {contact.name}\n\n{header}\n\n{hint}"


def _btn(text: str, action: PeriodSubAction) -> InlineKeyboardButton:
    return InlineKeyboardButton(
        text=text, callback_data=PeriodSub(action=action).pack(),
    )


def build_sub_period_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [_btn(PeriodWaitingTemplates.btn_start_coke(), PeriodSubAction.WAITING_START_COKE)],
            [_btn(PeriodWaitingTemplates.btn_reschedule(), PeriodSubAction.WAITING_RESCHEDULE)],
            [_btn(PeriodWaitingTemplates.btn_cancel_action(), PeriodSubAction.WAITING_CANCEL)],
            [_btn(PeriodWaitingTemplates.btn_back(), PeriodSubAction.WAITING_BACK)],
        ],
    )


async def render_sub_period(
    bot: Bot,
    telegram_id: int,
    *,
    contact: Contact,
    state: PeriodTrackState,
    msg_id: int,
    now: date | None = None,
) -> None:
    text = build_sub_period_text(
        contact=contact, state=state, now=now or business_today(),
    )
    kb = build_sub_period_keyboard()
    await edit_message(
        bot, chat_id=telegram_id, message_id=msg_id, text=text,
        reply_markup=kb, parse_mode=None,
    )


_pending_sub_period_renders: set[asyncio.Task[None]] = set()


def _on_done(task: asyncio.Task[None]) -> None:
    _pending_sub_period_renders.discard(task)
    if not task.cancelled() and task.exception() is not None:
        logger.error(
            "background_sub_period_render_failed",
            task_name=task.get_name(),
            exc_info=task.exception(),
        )


def fire_and_forget_sub_period_render(
    bot: Bot,
    telegram_id: int,
    *,
    contact: Contact,
    state: PeriodTrackState,
    msg_id: int,
) -> None:
    task = asyncio.create_task(
        render_sub_period(
            bot, telegram_id, contact=contact, state=state, msg_id=msg_id,
        ),
        name=f"pot-sub-period-{telegram_id}-{contact.id}",
    )
    _pending_sub_period_renders.add(task)
    task.add_done_callback(_on_done)


async def drain_pending_sub_period_renders() -> None:
    if _pending_sub_period_renders:
        await asyncio.gather(*_pending_sub_period_renders, return_exceptions=True)
```

- [ ] **Step 6.4: Run sub_period tests**

Run: `uv run pytest tests/potential/features/potential_pipeline/render/test_sub_period.py -x -q`
Expected: PASS.

- [ ] **Step 6.5: Failing test for sub_coke**

Create `tests/potential/features/potential_pipeline/render/test_sub_coke.py`:

```python
"""Sub-card "Пьёт коки" — text + keyboard."""

from __future__ import annotations

from datetime import date

import pytest

from libs.i18n import _lang_var
from potential.features.potential_pipeline.render.sub_coke import (
    build_sub_coke_keyboard,
    build_sub_coke_text,
)
from potential.models.enums import TrackStateKind
from potential.models.track_state import PeriodTrackState

# Reuse contact factory from test_sub_period.
from tests.potential.features.potential_pipeline.render.test_sub_period import (  # type: ignore[import-not-found]
    _make_contact,
)


def _state(day: int, start: date | None = None) -> PeriodTrackState:
    return PeriodTrackState(
        kind=TrackStateKind.COKE_ACTIVE,
        coke_start=start or date(2026, 4, 25),
        coke_day=day,
        coke_event_id=9,
    )


@pytest.fixture
def ru():
    t = _lang_var.set("ru")
    try:
        yield
    finally:
        _lang_var.reset(t)


@pytest.fixture
def uz():
    t = _lang_var.set("uz")
    try:
        yield
    finally:
        _lang_var.reset(t)


def test_day_1_ru(ru) -> None:
    text = build_sub_coke_text(
        contact=_make_contact(), state=_state(1), now=date(2026, 4, 25),
    )
    assert "💊 Пьёт коки с 25.04.2026" in text
    assert "💡 День 1 из 21" in text


def test_day_7_ru(ru) -> None:
    text = build_sub_coke_text(
        contact=_make_contact(), state=_state(7), now=date(2026, 5, 1),
    )
    assert "💡 День 7 из 21" in text


def test_day_21_last_ru(ru) -> None:
    text = build_sub_coke_text(
        contact=_make_contact(), state=_state(21), now=date(2026, 5, 15),
    )
    assert "✅ Сегодня последний день" in text


def test_day_22_overdue_ru(ru) -> None:
    text = build_sub_coke_text(
        contact=_make_contact(), state=_state(22), now=date(2026, 5, 16),
    )
    assert "🔴 Курс закончился" in text


def test_keyboard(ru) -> None:
    kb = build_sub_coke_keyboard()
    labels = [b.text for row in kb.inline_keyboard for b in row]
    assert "✅ Закончила курс" in labels
    assert "❌ Перестала пить" in labels
    assert "◀ Назад" in labels


def test_uz_branch(uz) -> None:
    text = build_sub_coke_text(
        contact=_make_contact(), state=_state(1), now=date(2026, 4, 25),
    )
    assert "Kokini ichmoqda" in text
```

- [ ] **Step 6.6: Implement `sub_coke.py`** (mirrors sub_period structurally)

Create `potential/features/potential_pipeline/render/sub_coke.py`:

```python
"""Sub-card "Пьёт коки" — text + keyboard + edit + fire-and-forget."""

from __future__ import annotations

import asyncio
from datetime import date

import structlog
from aiogram import Bot
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from call_bot.models.contact import Contact
from libs.common.time import business_today
from libs.i18n import _lang_var
from libs.telegram.edit_message import edit_message
from potential.common.hints import compute_hint
from potential.features.potential_pipeline.callbacks import (
    PeriodSub,
    PeriodSubAction,
)
from potential.features.potential_pipeline.templates.period_templates import (
    COKE_HINTS_RU,
    COKE_HINTS_UZ,
    CokeActiveTemplates,
)
from potential.models.track_state import PeriodTrackState

logger = structlog.get_logger(__name__)

_DD_MM_YYYY = "%d.%m.%Y"


def _hint(state: PeriodTrackState) -> str:
    table = COKE_HINTS_UZ if _lang_var.get() == "uz" else COKE_HINTS_RU
    # compute_hint takes a single number; for coke we pass the day directly.
    return compute_hint(state.coke_day, table)


def build_sub_coke_text(
    *, contact: Contact, state: PeriodTrackState, now: date,
) -> str:
    assert state.coke_start is not None
    header = CokeActiveTemplates.header(
        start_iso=state.coke_start.strftime(_DD_MM_YYYY),
    )
    return f"👩 {contact.name}\n\n{header}\n{_hint(state)}"


def _btn(text: str, action: PeriodSubAction) -> InlineKeyboardButton:
    return InlineKeyboardButton(
        text=text, callback_data=PeriodSub(action=action).pack(),
    )


def build_sub_coke_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [_btn(CokeActiveTemplates.btn_finish(), PeriodSubAction.COKE_FINISH)],
            [_btn(CokeActiveTemplates.btn_stop(), PeriodSubAction.COKE_STOP)],
            [_btn(CokeActiveTemplates.btn_back(), PeriodSubAction.COKE_BACK)],
        ],
    )


async def render_sub_coke(
    bot: Bot,
    telegram_id: int,
    *,
    contact: Contact,
    state: PeriodTrackState,
    msg_id: int,
    now: date | None = None,
) -> None:
    text = build_sub_coke_text(
        contact=contact, state=state, now=now or business_today(),
    )
    await edit_message(
        bot, chat_id=telegram_id, message_id=msg_id, text=text,
        reply_markup=build_sub_coke_keyboard(), parse_mode=None,
    )


_pending_sub_coke_renders: set[asyncio.Task[None]] = set()


def _on_done(task: asyncio.Task[None]) -> None:
    _pending_sub_coke_renders.discard(task)
    if not task.cancelled() and task.exception() is not None:
        logger.error(
            "background_sub_coke_render_failed",
            task_name=task.get_name(),
            exc_info=task.exception(),
        )


def fire_and_forget_sub_coke_render(
    bot: Bot,
    telegram_id: int,
    *,
    contact: Contact,
    state: PeriodTrackState,
    msg_id: int,
) -> None:
    task = asyncio.create_task(
        render_sub_coke(
            bot, telegram_id, contact=contact, state=state, msg_id=msg_id,
        ),
        name=f"pot-sub-coke-{telegram_id}-{contact.id}",
    )
    _pending_sub_coke_renders.add(task)
    task.add_done_callback(_on_done)


async def drain_pending_sub_coke_renders() -> None:
    if _pending_sub_coke_renders:
        await asyncio.gather(*_pending_sub_coke_renders, return_exceptions=True)
```

- [ ] **Step 6.7: Run all sub-card tests**

Run: `uv run pytest tests/potential/features/potential_pipeline/render/ -x -q`
Expected: PASS.

- [ ] **Step 6.8: Commit**

```bash
git add potential/features/potential_pipeline/render/sub_period.py \
        potential/features/potential_pipeline/render/sub_coke.py \
        tests/potential/features/potential_pipeline/render/test_sub_period.py \
        tests/potential/features/potential_pipeline/render/test_sub_coke.py
git commit -m "feat(s4): sub-card renderers for waiting period + coke active"
```

---

## Task 7: `PeriodService` + 6 ISP Protocols + provider

**Why now:** Saves are about to land (Tasks 8-13). Per `architecture.md` and `handlers.md`, handlers are thin — they don't write events directly. The orchestration (event payload construction + repo call + card refresh trigger) lives in `PeriodService`. Six narrow Protocols (one per use-case) wired through a single REQUEST-scope provider satisfy ISP.

**Files:**
- Create: `potential/services/period_service.py`
- Modify: `potential/services/protocols.py` — add 6 narrow Protocols.
- Create: `potential/providers/period_service.py`
- Create: `tests/potential/services/test_period_service.py`
- Modify: `tests/potential/conftest.py` — add `period_service` mock + provide.

- [ ] **Step 7.1: Add Protocols**

Append to `potential/services/protocols.py`:

```python
class PeriodWaitingSaver(Protocol):
    async def save_waiting_period(
        self,
        *,
        contact_id: int,
        telegram_id: int,
        expected_date: date,
    ) -> int:
        """Append action_scheduled(period_waiting). Returns event id."""


class CokeStartTransition(Protocol):
    async def start_coke_from_waiting(
        self,
        *,
        contact_id: int,
        telegram_id: int,
        previous_waiting_event_id: int,
        start_date: date,
    ) -> tuple[int, int]:
        """Atomic 2-event transaction:
        - action_completed(period_started, previous_event_id=...)
        - action_scheduled(coke_course, start_date=...)
        Returns (completed_id, scheduled_id).
        """


class PeriodReschedule(Protocol):
    async def reschedule_waiting(
        self,
        *,
        contact_id: int,
        telegram_id: int,
        previous_event_id: int,
        new_expected_date: date,
    ) -> int:
        """Append action_extended for the active waiting period."""


class PeriodCanceller(Protocol):
    async def cancel_waiting_period(
        self,
        *,
        contact_id: int,
        telegram_id: int,
        previous_event_id: int,
        reason_ru: str,
        reason_uz: str,
        original_lang: str,
        normalized_by_llm: bool,
    ) -> int:
        """Append action_cancelled(period_cancelled). Bilingual reason persisted."""


class CokeFinisher(Protocol):
    async def finish_coke(
        self,
        *,
        contact_id: int,
        telegram_id: int,
        previous_event_id: int,
    ) -> int:
        """Append action_completed(coke_course_finished)."""


class CokeStopper(Protocol):
    async def stop_coke(
        self,
        *,
        contact_id: int,
        telegram_id: int,
        previous_event_id: int,
        reason_ru: str,
        reason_uz: str,
        original_lang: str,
        normalized_by_llm: bool,
    ) -> int:
        """Append action_cancelled(stopped_coke)."""
```

(Add `from datetime import date` + `from typing import Protocol` imports if missing.)

- [ ] **Step 7.2: Failing test**

Create `tests/potential/services/test_period_service.py`:

```python
"""PeriodService unit tests — exercises all 6 methods."""

from __future__ import annotations

from datetime import date
from unittest.mock import AsyncMock

import pytest

from potential.models.enums import EventType, ReasonCode
from potential.services.period_service import PeriodService


@pytest.fixture
def event_writer() -> AsyncMock:
    m = AsyncMock()
    m.append = AsyncMock(return_value=42)
    m.complete_and_schedule = AsyncMock(return_value=(43, 44))
    return m


@pytest.fixture
def service(event_writer) -> PeriodService:
    return PeriodService(events=event_writer)


@pytest.mark.asyncio
async def test_save_waiting_period(service, event_writer) -> None:
    eid = await service.save_waiting_period(
        contact_id=42, telegram_id=99, expected_date=date(2026, 4, 25),
    )
    assert eid == 42
    event_writer.append.assert_awaited_once()
    kwargs = event_writer.append.await_args.kwargs
    assert kwargs["contact_id"] == 42
    assert kwargs["event_type"] == EventType.ACTION_SCHEDULED
    assert kwargs["payload"] == {
        "kind": "period_waiting",
        "expected_date": "2026-04-25",
    }
    assert kwargs["created_by"] == 99


@pytest.mark.asyncio
async def test_start_coke_from_waiting(service, event_writer) -> None:
    completed, scheduled = await service.start_coke_from_waiting(
        contact_id=42, telegram_id=99,
        previous_waiting_event_id=7, start_date=date(2026, 4, 25),
    )
    assert (completed, scheduled) == (43, 44)
    event_writer.complete_and_schedule.assert_awaited_once()
    kw = event_writer.complete_and_schedule.await_args.kwargs
    assert kw["completed_event_type"] == EventType.ACTION_COMPLETED
    assert kw["completed_payload"] == {
        "previous_event_id": 7,
        "reason_code": ReasonCode.PERIOD_STARTED.value,
    }
    assert kw["scheduled_event_type"] == EventType.ACTION_SCHEDULED
    assert kw["scheduled_payload"] == {
        "kind": "coke_course",
        "start_date": "2026-04-25",
    }


@pytest.mark.asyncio
async def test_reschedule_waiting(service, event_writer) -> None:
    await service.reschedule_waiting(
        contact_id=42, telegram_id=99,
        previous_event_id=7, new_expected_date=date(2026, 4, 28),
    )
    kw = event_writer.append.await_args.kwargs
    assert kw["event_type"] == EventType.ACTION_EXTENDED
    assert kw["payload"] == {
        "previous_event_id": 7,
        "new_expected_date": "2026-04-28",
    }


@pytest.mark.asyncio
async def test_cancel_waiting_period(service, event_writer) -> None:
    await service.cancel_waiting_period(
        contact_id=42, telegram_id=99, previous_event_id=7,
        reason_ru="ошибка", reason_uz="xato",
        original_lang="ru", normalized_by_llm=True,
    )
    kw = event_writer.append.await_args.kwargs
    assert kw["event_type"] == EventType.ACTION_CANCELLED
    assert kw["payload"] == {
        "previous_event_id": 7,
        "reason_code": ReasonCode.PERIOD_CANCELLED.value,
        "reason_ru": "ошибка",
        "reason_uz": "xato",
        "original_lang": "ru",
        "normalized_by_llm": True,
    }


@pytest.mark.asyncio
async def test_finish_coke(service, event_writer) -> None:
    await service.finish_coke(
        contact_id=42, telegram_id=99, previous_event_id=9,
    )
    kw = event_writer.append.await_args.kwargs
    assert kw["payload"] == {
        "previous_event_id": 9,
        "reason_code": ReasonCode.COKE_COURSE_FINISHED.value,
    }


@pytest.mark.asyncio
async def test_stop_coke(service, event_writer) -> None:
    await service.stop_coke(
        contact_id=42, telegram_id=99, previous_event_id=9,
        reason_ru="побочки", reason_uz="yon ta'sirlar",
        original_lang="ru", normalized_by_llm=True,
    )
    kw = event_writer.append.await_args.kwargs
    assert kw["payload"]["reason_code"] == ReasonCode.STOPPED_COKE.value
```

- [ ] **Step 7.3: Implement `PeriodService`**

Create `potential/services/period_service.py`:

```python
"""PeriodService — Track A event-write orchestration.

Each method takes primitives (no Telegram types). Builds the event payload
per `db-schema.md` + `period-flow.md`, calls `EventWriter` (single append)
or `complete_and_schedule` (atomic 2-event transaction).

Card refresh is the handler's job — the service stays Telegram-free so it
can be unit-tested with a single AsyncMock.
"""

from __future__ import annotations

from datetime import date

import structlog

from potential.models.enums import EventType, ReasonCode
from potential.repositories.protocols import EventWriter

logger = structlog.get_logger(__name__)


class PeriodService:
    __slots__ = ("_events",)

    def __init__(self, *, events: EventWriter) -> None:
        self._events = events

    async def save_waiting_period(
        self,
        *,
        contact_id: int,
        telegram_id: int,
        expected_date: date,
    ) -> int:
        eid = await self._events.append(
            contact_id=contact_id,
            event_type=EventType.ACTION_SCHEDULED,
            payload={
                "kind": "period_waiting",
                "expected_date": expected_date.isoformat(),
            },
            created_by=telegram_id,
        )
        logger.info(
            "period_waiting_saved",
            contact_id=contact_id, telegram_id=telegram_id, event_id=eid,
        )
        return eid

    async def start_coke_from_waiting(
        self,
        *,
        contact_id: int,
        telegram_id: int,
        previous_waiting_event_id: int,
        start_date: date,
    ) -> tuple[int, int]:
        completed_id, scheduled_id = await self._events.complete_and_schedule(
            contact_id=contact_id,
            completed_event_type=EventType.ACTION_COMPLETED,
            completed_payload={
                "previous_event_id": previous_waiting_event_id,
                "reason_code": ReasonCode.PERIOD_STARTED.value,
            },
            scheduled_event_type=EventType.ACTION_SCHEDULED,
            scheduled_payload={
                "kind": "coke_course",
                "start_date": start_date.isoformat(),
            },
            created_by=telegram_id,
        )
        logger.info(
            "coke_started_from_waiting",
            contact_id=contact_id, telegram_id=telegram_id,
            completed_id=completed_id, scheduled_id=scheduled_id,
        )
        return completed_id, scheduled_id

    async def reschedule_waiting(
        self,
        *,
        contact_id: int,
        telegram_id: int,
        previous_event_id: int,
        new_expected_date: date,
    ) -> int:
        eid = await self._events.append(
            contact_id=contact_id,
            event_type=EventType.ACTION_EXTENDED,
            payload={
                "previous_event_id": previous_event_id,
                "new_expected_date": new_expected_date.isoformat(),
            },
            created_by=telegram_id,
        )
        logger.info(
            "period_waiting_rescheduled",
            contact_id=contact_id, telegram_id=telegram_id, event_id=eid,
        )
        return eid

    async def cancel_waiting_period(
        self,
        *,
        contact_id: int,
        telegram_id: int,
        previous_event_id: int,
        reason_ru: str,
        reason_uz: str,
        original_lang: str,
        normalized_by_llm: bool,
    ) -> int:
        eid = await self._events.append(
            contact_id=contact_id,
            event_type=EventType.ACTION_CANCELLED,
            payload={
                "previous_event_id": previous_event_id,
                "reason_code": ReasonCode.PERIOD_CANCELLED.value,
                "reason_ru": reason_ru,
                "reason_uz": reason_uz,
                "original_lang": original_lang,
                "normalized_by_llm": normalized_by_llm,
            },
            created_by=telegram_id,
        )
        logger.info(
            "period_waiting_cancelled",
            contact_id=contact_id, telegram_id=telegram_id, event_id=eid,
        )
        return eid

    async def finish_coke(
        self,
        *,
        contact_id: int,
        telegram_id: int,
        previous_event_id: int,
    ) -> int:
        eid = await self._events.append(
            contact_id=contact_id,
            event_type=EventType.ACTION_COMPLETED,
            payload={
                "previous_event_id": previous_event_id,
                "reason_code": ReasonCode.COKE_COURSE_FINISHED.value,
            },
            created_by=telegram_id,
        )
        logger.info(
            "coke_finished",
            contact_id=contact_id, telegram_id=telegram_id, event_id=eid,
        )
        return eid

    async def stop_coke(
        self,
        *,
        contact_id: int,
        telegram_id: int,
        previous_event_id: int,
        reason_ru: str,
        reason_uz: str,
        original_lang: str,
        normalized_by_llm: bool,
    ) -> int:
        eid = await self._events.append(
            contact_id=contact_id,
            event_type=EventType.ACTION_CANCELLED,
            payload={
                "previous_event_id": previous_event_id,
                "reason_code": ReasonCode.STOPPED_COKE.value,
                "reason_ru": reason_ru,
                "reason_uz": reason_uz,
                "original_lang": original_lang,
                "normalized_by_llm": normalized_by_llm,
            },
            created_by=telegram_id,
        )
        logger.info(
            "coke_stopped",
            contact_id=contact_id, telegram_id=telegram_id, event_id=eid,
        )
        return eid
```

- [ ] **Step 7.4: Provider**

Create `potential/providers/period_service.py`:

```python
"""PeriodServiceProvider — REQUEST scope, vends 6 narrow Protocols."""

from __future__ import annotations

from dishka import AnyOf, Provider, Scope, provide

from potential.repositories.protocols import EventWriter
from potential.services.period_service import PeriodService
from potential.services.protocols import (
    CokeFinisher,
    CokeStartTransition,
    CokeStopper,
    PeriodCanceller,
    PeriodReschedule,
    PeriodWaitingSaver,
)


class PeriodServiceProvider(Provider):
    @provide(scope=Scope.REQUEST)
    def period_service(
        self,
        events: EventWriter,
    ) -> AnyOf[
        PeriodService,
        PeriodWaitingSaver,
        CokeStartTransition,
        PeriodReschedule,
        PeriodCanceller,
        CokeFinisher,
        CokeStopper,
    ]:
        return PeriodService(events=events)
```

- [ ] **Step 7.5: Update conftest mock**

In `tests/potential/conftest.py` — add to `PotentialMockHolder`:

```python
period_service: AsyncMock = field(default_factory=AsyncMock)
```

And to `PotentialTestProvider`:

```python
@provide(scope=Scope.REQUEST)
def period_service(self) -> AnyOf[
    PeriodWaitingSaver, CokeStartTransition, PeriodReschedule,
    PeriodCanceller, CokeFinisher, CokeStopper,
]:
    return self._holder.period_service
```

(Add the imports at the top.)

- [ ] **Step 7.6: Run service + provider tests**

Run: `uv run pytest tests/potential/services/test_period_service.py tests/potential/providers/ -x -q`
Expected: PASS.

- [ ] **Step 7.7: Commit**

```bash
git add potential/services/period_service.py potential/services/protocols.py \
        potential/providers/period_service.py \
        tests/potential/services/test_period_service.py \
        tests/potential/conftest.py
git commit -m "feat(s4): PeriodService + 6 ISP protocols + REQUEST-scope provider

Track A handlers stay thin — orchestration of event payload + repo call
moves into PeriodService. AnyOf wires one concrete to 6 narrow Protocols
so each handler injects only what it uses (ISP)."
```

---

## Task 8: PERIOD-button dispatcher — MODIFY `handle_pot_card_action` (not new router)

**Why now:** With state, sub-cards, and service in place, we can wire the entry-point click. Per `period-flow.md` "Точка входа", `PotCard.PERIOD` routes by current `track_a.kind`. Empty + closed → start `period_waiting_picker` (DatePicker entry); waiting active → render sub-period; coke active → render sub-coke.

**IMPORTANT aiogram routing caveat:** S2's `handle_pot_card_action` is already registered on `PotCard.filter()` — it catches **every** `PotCard` action (BACK_TO_LIST + disabled popups). Per aiogram rule "first handler with all filters passing; return stops propagation", a parallel router on `PotCard.filter(F.action == PERIOD)` never fires — S2's handler runs first and returns. **We MUST route PERIOD from inside `handle_pot_card_action`, not via a sibling router.** The dispatch logic stays in a module-level helper (`handle_period_entry`) for testability; `handle_pot_card_action` gets one new branch `if action == CardAction.PERIOD: await handle_period_entry(...); return`.

**Files:**
- Create: `potential/features/potential_pipeline/handlers/track_a/__init__.py`
- Create: `potential/features/potential_pipeline/handlers/track_a/dispatcher.py` — `handle_period_entry` helper (no router factory).
- Create: `tests/potential/features/potential_pipeline/handlers/track_a/__init__.py`
- Create: `tests/potential/features/potential_pipeline/handlers/track_a/test_dispatcher.py`
- Modify: `potential/features/potential_pipeline/handlers/card.py` —
  - REMOVE `PERIOD` from `_DISABLED_ACTIONS`.
  - ADD a new branch in `handle_pot_card_action`: `if action == CardAction.PERIOD: await handle_period_entry(callback, state, card_fetcher=card_fetcher, enter_period_picker=enter_period_picker); return`.
  - ADD `FromDishka[CardFetcher]` to the S2 `on_card_action` `@inject`-wrapped signature; pass through to `handle_pot_card_action`.
  - ADD `enter_period_picker` import from Task 9 (explicit module-level, easier to mock in tests).

- [ ] **Step 8.1: Failing test**

Create `tests/potential/features/potential_pipeline/handlers/track_a/test_dispatcher.py`:

```python
"""Dispatcher routes PotCard.PERIOD by track_a.kind."""

from __future__ import annotations

from datetime import date, datetime, timezone
from unittest.mock import AsyncMock, MagicMock

import pytest

from aiogram.fsm.context import FSMContext
from aiogram.fsm.storage.memory import MemoryStorage, SimpleEventIsolation
from aiogram.fsm.state import State, StatesGroup

from potential.features.potential_pipeline.handlers.track_a.dispatcher import (
    handle_period_entry,
)
from potential.models.enums import TrackStateKind
from potential.models.track_state import PeriodTrackState


class _SG(StatesGroup):
    waiting_date = State()


@pytest.mark.asyncio
async def test_empty_starts_picker(monkeypatch) -> None:
    """track_a.kind == EMPTY → call _enter_waiting_picker (DatePicker entry)."""
    callback = MagicMock()
    callback.from_user.id = 99
    callback.bot = MagicMock()
    callback.message.message_id = 555
    callback.message.message_thread_id = 7

    storage = MemoryStorage()
    state = FSMContext(
        storage=storage,
        key=storage.get_key(bot_id=1, chat_id=99, user_id=99, thread_id=7),
    )
    await state.update_data(contact_id=42)

    card = MagicMock()
    card.contact = MagicMock(id=42, name="X")
    card.track_a = PeriodTrackState(kind=TrackStateKind.EMPTY)
    card_fetcher = AsyncMock()
    card_fetcher.fetch_card = AsyncMock(return_value=card)

    enter_picker = AsyncMock()
    render_period = AsyncMock()
    render_coke = AsyncMock()

    await handle_period_entry(
        callback, state,
        card_fetcher=card_fetcher,
        enter_period_picker=enter_picker,
        render_sub_period=render_period,
        render_sub_coke=render_coke,
    )
    enter_picker.assert_awaited_once()
    render_period.assert_not_awaited()
    render_coke.assert_not_awaited()


@pytest.mark.asyncio
async def test_waiting_period_renders_sub_period() -> None:
    callback = MagicMock()
    callback.from_user.id = 99
    callback.bot = MagicMock()
    callback.message.message_id = 555
    callback.message.message_thread_id = 7

    storage = MemoryStorage()
    state = FSMContext(
        storage=storage,
        key=storage.get_key(bot_id=1, chat_id=99, user_id=99, thread_id=7),
    )
    await state.update_data(contact_id=42)

    card = MagicMock()
    card.contact = MagicMock(id=42, name="X")
    card.track_a = PeriodTrackState(
        kind=TrackStateKind.WAITING_PERIOD,
        expected=date(2026, 4, 25),
        waiting_event_id=7,
    )
    card_fetcher = AsyncMock()
    card_fetcher.fetch_card = AsyncMock(return_value=card)

    render_period = AsyncMock()
    enter_picker = AsyncMock()
    render_coke = AsyncMock()

    await handle_period_entry(
        callback, state,
        card_fetcher=card_fetcher,
        enter_period_picker=enter_picker,
        render_sub_period=render_period,
        render_sub_coke=render_coke,
    )
    render_period.assert_awaited_once()
    enter_picker.assert_not_awaited()


@pytest.mark.asyncio
async def test_coke_active_renders_sub_coke() -> None:
    callback = MagicMock()
    callback.from_user.id = 99
    callback.bot = MagicMock()
    callback.message.message_id = 555
    callback.message.message_thread_id = 7

    storage = MemoryStorage()
    state = FSMContext(
        storage=storage,
        key=storage.get_key(bot_id=1, chat_id=99, user_id=99, thread_id=7),
    )
    await state.update_data(contact_id=42)

    card = MagicMock()
    card.contact = MagicMock(id=42, name="X")
    card.track_a = PeriodTrackState(
        kind=TrackStateKind.COKE_ACTIVE,
        coke_start=date(2026, 4, 25),
        coke_day=7,
        coke_event_id=9,
    )
    card_fetcher = AsyncMock()
    card_fetcher.fetch_card = AsyncMock(return_value=card)

    render_coke = AsyncMock()
    render_period = AsyncMock()
    enter_picker = AsyncMock()

    await handle_period_entry(
        callback, state,
        card_fetcher=card_fetcher,
        enter_period_picker=enter_picker,
        render_sub_period=render_period,
        render_sub_coke=render_coke,
    )
    render_coke.assert_awaited_once()


@pytest.mark.asyncio
async def test_closed_starts_picker_for_new_cycle() -> None:
    """CLOSED_SUCCESS → start a new waiting cycle (per period-flow.md §2)."""
    callback = MagicMock()
    callback.from_user.id = 99
    callback.bot = MagicMock()
    callback.message.message_id = 555
    callback.message.message_thread_id = 0

    storage = MemoryStorage()
    state = FSMContext(
        storage=storage,
        key=storage.get_key(bot_id=1, chat_id=99, user_id=99, thread_id=0),
    )
    await state.update_data(contact_id=42)

    card = MagicMock()
    card.contact = MagicMock(id=42, name="X")
    card.track_a = PeriodTrackState(kind=TrackStateKind.CLOSED_SUCCESS)
    card_fetcher = AsyncMock()
    card_fetcher.fetch_card = AsyncMock(return_value=card)

    enter_picker = AsyncMock()
    await handle_period_entry(
        callback, state,
        card_fetcher=card_fetcher,
        enter_period_picker=enter_picker,
        render_sub_period=AsyncMock(),
        render_sub_coke=AsyncMock(),
    )
    enter_picker.assert_awaited_once()
```

- [ ] **Step 8.2: Implement `dispatcher.py`** (helper only, no router)

Create `potential/features/potential_pipeline/handlers/track_a/dispatcher.py`:

```python
"""PotCard.PERIOD dispatch — picks DatePicker entry vs sub-card render
based on the current `track_a.kind` (per period-flow.md "Точка входа").

NOT a standalone router. S2's `handle_pot_card_action` (in
`handlers/card.py`) calls `handle_period_entry` when `action == PERIOD`,
because registering a sibling router on `PotCard.filter(F.action ==
CardAction.PERIOD)` is consumed by S2's broader `PotCard.filter()` handler
first (aiogram "first handler wins" rule).
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable

import structlog
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery

from potential.features.potential_pipeline.render.sub_coke import (
    render_sub_coke as _render_sub_coke_default,
)
from potential.features.potential_pipeline.render.sub_period import (
    render_sub_period as _render_sub_period_default,
)
from potential.models.enums import TrackStateKind
from potential.services.protocols import CardFetcher

logger = structlog.get_logger(__name__)


# Function type for the picker entry — imported lazily from period_waiting_picker
# to avoid a circular import (picker module imports render funcs too).
EnterPeriodPicker = Callable[[CallbackQuery, FSMContext, int], Awaitable[None]]


async def handle_period_entry(
    callback: CallbackQuery,
    state: FSMContext,
    *,
    card_fetcher: CardFetcher,
    enter_period_picker: EnterPeriodPicker,
    render_sub_period=_render_sub_period_default,
    render_sub_coke=_render_sub_coke_default,
) -> None:
    """Pure business-free dispatch: fetch card, branch on track_a.kind."""
    assert callback.from_user is not None
    assert callback.bot is not None
    assert callback.message is not None
    telegram_id = callback.from_user.id
    data = await state.get_data()
    contact_id_raw = data.get("contact_id")
    if contact_id_raw is None:
        logger.warning(
            "track_a_dispatch_no_contact_id", telegram_id=telegram_id,
        )
        return
    contact_id = int(contact_id_raw)

    card = await card_fetcher.fetch_card(
        contact_id=contact_id, telegram_id=telegram_id,
    )
    track_a = card.track_a
    msg_id = callback.message.message_id

    if track_a.kind in (
        TrackStateKind.EMPTY,
        TrackStateKind.CLOSED_SUCCESS,
        TrackStateKind.CLOSED_NEGATIVE,
    ):
        logger.info(
            "track_a_dispatch_picker",
            telegram_id=telegram_id,
            contact_id=contact_id,
            from_kind=track_a.kind.value,
        )
        await enter_period_picker(callback, state, contact_id)
        return

    if track_a.kind == TrackStateKind.WAITING_PERIOD:
        logger.info(
            "track_a_dispatch_sub_period",
            telegram_id=telegram_id, contact_id=contact_id,
        )
        await render_sub_period(
            callback.bot, telegram_id,
            contact=card.contact, state=track_a, msg_id=msg_id,
        )
        return

    if track_a.kind == TrackStateKind.COKE_ACTIVE:
        logger.info(
            "track_a_dispatch_sub_coke",
            telegram_id=telegram_id, contact_id=contact_id,
        )
        await render_sub_coke(
            callback.bot, telegram_id,
            contact=card.contact, state=track_a, msg_id=msg_id,
        )
        return

    # Defensive — should be unreachable per compute_track_a's exhaustive set.
    logger.warning(
        "track_a_dispatch_unknown_kind",
        telegram_id=telegram_id, contact_id=contact_id,
        kind=track_a.kind.value,
    )
```

- [ ] **Step 8.2.5: Modify S2's `handle_pot_card_action` to delegate PERIOD**

Edit `potential/features/potential_pipeline/handlers/card.py`:

```python
# OLD head of function:
async def handle_pot_card_action(
    callback: CallbackQuery,
    callback_data: PotCard,
    callback_answer: CallbackAnswer,
    state: FSMContext,
    *,
    session: RedisPotentialSession,
    list_fetcher: ListPageFetcher,
) -> None:

# NEW — add card_fetcher DI + Track A delegation:
async def handle_pot_card_action(
    callback: CallbackQuery,
    callback_data: PotCard,
    callback_answer: CallbackAnswer,
    state: FSMContext,
    *,
    session: RedisPotentialSession,
    list_fetcher: ListPageFetcher,
    card_fetcher: CardFetcher,  # NEW
) -> None:
    assert callback.from_user is not None
    assert callback.bot is not None
    telegram_id = callback.from_user.id
    action = callback_data.action

    if action == CardAction.BACK_TO_LIST:
        # (S2 code unchanged)
        ...
        return

    if action == CardAction.PERIOD:
        from potential.features.potential_pipeline.handlers.track_a.dispatcher import (
            handle_period_entry,
        )
        from potential.features.potential_pipeline.handlers.track_a.period_waiting_picker import (
            enter_period_picker,
        )
        await handle_period_entry(
            callback, state,
            card_fetcher=card_fetcher, enter_period_picker=enter_period_picker,
        )
        return

    # Remaining disabled actions -> dev popup.
    popup_if(
        callback_answer,
        condition=action in _DISABLED_ACTIONS,
        text=MainCardTemplates.popup_feature_in_development(),
    )
```

Also edit the Dishka wrapper `on_card_action` in `create_card_router()` to inject `card_fetcher`:

```python
@router.callback_query(PotCard.filter())
@flags.callback_answer(pre=False)
@inject
async def on_card_action(
    callback: CallbackQuery,
    callback_data: PotCard,
    callback_answer: CallbackAnswer,
    state: FSMContext,
    session: FromDishka[RedisPotentialSession],
    list_fetcher: FromDishka[ListPageFetcher],
    card_fetcher: FromDishka[CardFetcher],  # NEW
) -> None:
    await handle_pot_card_action(
        callback, callback_data, callback_answer, state,
        session=session, list_fetcher=list_fetcher,
        card_fetcher=card_fetcher,
    )
```

The dispatcher imports are inside the `if action == CardAction.PERIOD:` branch to keep import-time cost out of the hot path for BACK_TO_LIST / disabled actions (they're the common case for S4 until S5 lands).

- [ ] **Step 8.3: Remove `PERIOD` from `_DISABLED_ACTIONS`**

In the same edit of `potential/features/potential_pipeline/handlers/card.py`:

```python
_DISABLED_ACTIONS: frozenset[CardAction] = frozenset({
    # PERIOD removed in S4 — dispatched via handle_period_entry
    CardAction.ANALYSES, CardAction.OTHER,
    CardAction.FINAL, CardAction.HISTORY,
    CardAction.RETURN_TO_QUEUE, CardAction.ARCHIVE,
})
```

- [ ] **Step 8.4: Run dispatcher tests**

Run: `uv run pytest tests/potential/features/potential_pipeline/handlers/track_a/test_dispatcher.py -x -q`
Expected: PASS.

- [ ] **Step 8.5: Run quick suite (verify no regression in card handlers)**

Run: `uv run pytest tests/call_bot/ tests/libs/ tests/potential/ -x -q`
Expected: PASS. (Old test verifying PERIOD pops dev-popup must be updated — change assertion to ANALYSES or remove since PERIOD now routes.)

- [ ] **Step 8.6: Commit**

```bash
git add potential/features/potential_pipeline/handlers/track_a/__init__.py \
        potential/features/potential_pipeline/handlers/track_a/dispatcher.py \
        potential/features/potential_pipeline/handlers/card.py \
        tests/potential/features/potential_pipeline/handlers/track_a/
git commit -m "feat(s4): PotCard.PERIOD dispatcher routes by track_a.kind"
```

---

## Task 9: DatePickerFlow — period waiting (entry from main card empty/closed)

**Why now:** Dispatcher now calls `enter_period_picker` for new cycles. We wire the actual `DatePickerFlow` instance + on_selected closure that calls `PeriodService.save_waiting_period`.

**Files:**
- Create: `potential/features/potential_pipeline/handlers/track_a/period_waiting_picker.py`
- Create test: `tests/potential/features/potential_pipeline/handlers/track_a/test_period_waiting_picker.py`

- [ ] **Step 9.1: Implement `period_waiting_picker.py`**

Create `potential/features/potential_pipeline/handlers/track_a/period_waiting_picker.py`:

```python
"""DatePickerFlow instance for "Ждём месячные" — initial scheduling.

Entry: NOT a CallbackData filter — instead the dispatcher (Task 8)
explicitly calls `enter_period_picker(callback, state, contact_id)`.
We expose that function plus a Router holding the calendar handlers.
"""

from __future__ import annotations

from datetime import date

import structlog
from aiogram import Bot, Router
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup

from aiogram_calendar import SimpleCalendar, SimpleCalendarCallback
from libs.flows.date_picker import DatePickerConfig, create_date_picker_router
from libs.flows.text_input_llm import FlowStepAction, FlowStepCb
from libs.i18n import _lang_var
from libs.telegram.edit_message import edit_message
from potential.features.potential_pipeline.render.main_card import (
    fire_and_forget_card_render,
)
from potential.features.potential_pipeline.templates.period_templates import (
    PeriodWaitingTemplates,
)
from potential.services.protocols import CardFetcher, PeriodWaitingSaver

logger = structlog.get_logger(__name__)


class PeriodWaitingPickerSG(StatesGroup):
    waiting_date = State()


def _make_on_selected(
    *, saver: PeriodWaitingSaver, card_fetcher: CardFetcher,
):
    async def on_selected(
        bot: Bot,
        telegram_id: int,
        thread_id: int,  # noqa: ARG001  (kept for contract; unused for now)
        entity_id: int,
        entry_msg_id: int,
        chosen: date,
    ) -> None:
        await saver.save_waiting_period(
            contact_id=entity_id, telegram_id=telegram_id,
            expected_date=chosen,
        )
        # Re-render main card with the new state.
        card = await card_fetcher.fetch_card(
            contact_id=entity_id, telegram_id=telegram_id,
        )
        fire_and_forget_card_render(
            bot, telegram_id, card, msg_id=entry_msg_id,
        )

    return on_selected


def _make_cancel_to(*, card_fetcher: CardFetcher):
    async def cancel_to(
        bot: Bot, telegram_id: int, thread_id: int, msg_id: int,
    ) -> None:
        # Re-render the main card unchanged.
        card = await card_fetcher.fetch_card(
            contact_id=0,  # placeholder; we read from FSM data… wait — at cancel
            # state is already cleared. We must re-fetch via a different path.
            telegram_id=telegram_id,
        )
        # In practice cancel_to receives no contact_id; we need the constructor
        # to forward it. See task note below.
        fire_and_forget_card_render(
            bot, telegram_id, card, msg_id=msg_id,
        )
    return cancel_to
```

> **PM-S4-1 — DatePicker.cancel_to also needs entity_id.** The `cancel_to` callback signature is `Callable[[Bot, int, int, int], Awaitable[None]]` (`bot, tid, thread_id, msg_id`). Re-rendering the main card requires `contact_id` to call `card_fetcher.fetch_card`. Mitigation: extend `libs/flows/date_picker.py::CancelTo` the same way Task 3 extended `OnSelected` — add `entity_id: int` between `thread_id` and `msg_id`. Defer the change to **Task 9.1.5 (intra-task)** so the picker module compiles. Add the failing test at the same time.
>
> **Equivalent rule for `TextInputWithLLMFlow.cancel_to`** (`libs/flows/text_input_llm.py`) — extend `cancel_to: Callable[[Bot, int, int, int], Awaitable[None]]` to `Callable[[Bot, int, int, int, int], Awaitable[None]]` adding `entity_id` for the same reason. Bundled into Task 9.1.5.

- [ ] **Step 9.1.5: Extend `cancel_to` signatures in both flow constructors**

Modify:
- `libs/flows/date_picker.py`:
  - `CancelTo = Callable[[Bot, int, int, int, int], Awaitable[None]]`
  - In `_on_cancel`, read `entity_id = int(data.get(config.entity_id_key, 0))` BEFORE clear, forward to `config.cancel_to(...)`.
- `libs/flows/text_input_llm.py`:
  - Update `cancel_to` field type to add `entity_id: int`.
  - In `_on_cancel`, read `entity_id` BEFORE clear, forward.
- `tests/libs/flows/test_date_picker.py` + `test_text_input_llm.py` + `test_preconfirm.py`:
  - Update every `cancel_to` mock signature and assertion.

Run: `uv run pytest tests/libs/flows/ -x -q`
Expected: PASS after the per-test signature updates.

- [ ] **Step 9.2: Finalize `period_waiting_picker.py`**

After Step 9.1.5, replace the placeholder `_make_cancel_to` body with a real implementation:

```python
def _make_cancel_to(*, card_fetcher: CardFetcher):
    async def cancel_to(
        bot: Bot,
        telegram_id: int,
        thread_id: int,  # noqa: ARG001
        entity_id: int,
        msg_id: int,
    ) -> None:
        card = await card_fetcher.fetch_card(
            contact_id=entity_id, telegram_id=telegram_id,
        )
        fire_and_forget_card_render(
            bot, telegram_id, card, msg_id=msg_id,
        )
    return cancel_to
```

And add `enter_period_picker` + `build_router`:

```python
async def enter_period_picker(
    callback: CallbackQuery, state: FSMContext, contact_id: int,
) -> None:
    """Called by the PERIOD-dispatcher to switch to calendar mode."""
    assert callback.from_user is not None
    assert callback.bot is not None
    assert callback.message is not None
    lang = _lang_var.get()
    title = PeriodWaitingTemplates.picker_title()
    cancel_label = PeriodWaitingTemplates.btn_cancel_step()
    locale = "ru_RU" if lang == "ru" else "uz_UZ"
    try:
        calendar = SimpleCalendar(locale=locale)
    except Exception:
        calendar = SimpleCalendar()
    kb = await calendar.start_calendar()
    kb.inline_keyboard.append(
        [
            InlineKeyboardButton(
                text=cancel_label,
                callback_data=FlowStepCb(step=FlowStepAction.CANCEL).pack(),
            ),
        ],
    )
    await state.update_data(
        contact_id=contact_id,
        entry_thread_id=callback.message.message_thread_id or 0,
        entry_msg_id=callback.message.message_id,
    )
    await state.set_state(PeriodWaitingPickerSG.waiting_date)
    await edit_message(
        callback.bot,
        chat_id=callback.from_user.id,
        message_id=callback.message.message_id,
        text=f"👩 …\n\n{title}",
        reply_markup=kb,
    )


def build_router(
    *,
    saver: PeriodWaitingSaver,
    card_fetcher: CardFetcher,
) -> Router:
    """Build the DatePickerFlow Router for "Ждём месячные" scheduling."""
    return create_date_picker_router(
        DatePickerConfig(
            states=PeriodWaitingPickerSG,
            entry_filter=lambda evt: False,  # Entry is via enter_period_picker, not a filter.
            title_text=lambda tid, eid, lang: _async_title(),
            btn_cancel_label=PeriodWaitingTemplates.btn_cancel_step(),
            on_selected=_make_on_selected(saver=saver, card_fetcher=card_fetcher),
            cancel_to=_make_cancel_to(card_fetcher=card_fetcher),
        ),
    )


async def _async_title() -> str:
    return PeriodWaitingTemplates.picker_title()
```

> **Important:** the `entry_filter` is intentionally always-False — the dispatcher calls `enter_period_picker` directly, so we don't want the constructor's `_on_entry` handler to also fire on `PotCard.PERIOD` clicks. (Constructor still wires `waiting_date` calendar + cancel handlers we want.) Verify `libs/flows/date_picker.py` doesn't crash on always-False filter — `_on_entry` simply never matches.

- [ ] **Step 9.3: Tests**

Create `tests/potential/features/potential_pipeline/handlers/track_a/test_period_waiting_picker.py` — verify `enter_period_picker` sets FSM, edits message; verify `_make_on_selected` calls saver + re-renders card; verify `_make_cancel_to` re-renders card without saving.

(Test code mirrors S3 `test_date_picker.py` patterns; ~80 lines.)

- [ ] **Step 9.4: Run tests + commit**

```bash
git add libs/flows/date_picker.py libs/flows/text_input_llm.py \
        potential/features/potential_pipeline/handlers/track_a/period_waiting_picker.py \
        tests/libs/flows/ tests/potential/features/potential_pipeline/handlers/track_a/test_period_waiting_picker.py
git commit -m "feat(s4): period_waiting DatePicker + extend flow cancel_to with entity_id"
```

---

## Task 10: DatePickerFlow — coke start (sub-period [💊 Пьёт коки])

**Why now:** Sub-period sub-card has its [💊 Пьёт коки] button (PeriodSub.WAITING_START_COKE). Click → DatePicker for `start_date`. On select → `complete_and_schedule` two-event transaction via `PeriodService.start_coke_from_waiting`.

**Files:**
- Create: `potential/features/potential_pipeline/handlers/track_a/coke_start_picker.py`
- Create test: `tests/potential/features/potential_pipeline/handlers/track_a/test_coke_start_picker.py`

- [ ] **Step 10.1: Implement** (mirrors `period_waiting_picker.py`; differences:)

```python
class CokeStartPickerSG(StatesGroup):
    waiting_date = State()


def _make_on_selected(*, transition: CokeStartTransition, card_fetcher: CardFetcher):
    async def on_selected(bot, tid, thread_id, entity_id, entry_msg_id, chosen):
        # Re-fetch the card to grab the active waiting_event_id.
        card = await card_fetcher.fetch_card(
            contact_id=entity_id, telegram_id=tid,
        )
        prev_id = card.track_a.waiting_event_id
        if prev_id is None:
            logger.warning(
                "coke_start_no_active_waiting",
                telegram_id=tid, contact_id=entity_id,
            )
            return
        await transition.start_coke_from_waiting(
            contact_id=entity_id, telegram_id=tid,
            previous_waiting_event_id=prev_id, start_date=chosen,
        )
        # Re-fetch and render with new state (now COKE_ACTIVE).
        card2 = await card_fetcher.fetch_card(
            contact_id=entity_id, telegram_id=tid,
        )
        fire_and_forget_card_render(bot, tid, card2, msg_id=entry_msg_id)
    return on_selected


def _make_cancel_to(*, card_fetcher, render_sub_period):
    async def cancel_to(bot, tid, thread_id, entity_id, msg_id):
        # Cancel returns to the WAITING sub-card, NOT the main card.
        card = await card_fetcher.fetch_card(
            contact_id=entity_id, telegram_id=tid,
        )
        await render_sub_period(
            bot, tid, contact=card.contact, state=card.track_a, msg_id=msg_id,
        )
    return cancel_to


def enter_coke_start_picker(...):
    ...  # mirrors period_waiting picker, uses CokeActiveTemplates.picker_title()


def build_router(*, transition, card_fetcher, render_sub_period) -> Router:
    return create_date_picker_router(
        DatePickerConfig(
            states=CokeStartPickerSG,
            entry_filter=PeriodSub.filter(F.action == PeriodSubAction.WAITING_START_COKE),
            title_text=lambda tid, eid, lang: _title(),
            btn_cancel_label=PeriodWaitingTemplates.btn_cancel_step(),
            on_selected=_make_on_selected(
                transition=transition, card_fetcher=card_fetcher,
            ),
            cancel_to=_make_cancel_to(
                card_fetcher=card_fetcher, render_sub_period=render_sub_period,
            ),
        ),
    )
```

> Difference from Task 9: the `entry_filter` IS a real `PeriodSub.filter(...)` — the click directly fires the calendar (the constructor's `_on_entry` populates FSM data including `contact_id`. But `contact_id` isn't on the callback data; the previous handler — sub-period render — set FSM data when it ran. Wait: sub-period is rendered by the dispatcher OR by the cancel-to closure; neither writes `contact_id` afresh. **Verify**: `contact_id` was set by `handle_pot_list_open` (S2) when card opened, persists across `state.set_state` calls. After `enter_period_picker` clears state on cancel? **No** — cancel_to does NOT clear if it just renders sub-period. We must verify this in the test.

> **PM-S4-2 — sub-card cancel must restore `contact_id` to FSM.** The S2 `CardSG.viewing` state is cleared by `state.clear()` on flow entry/cancel paths in `libs/flows/`. After cancel, when the user clicks another sub-card button, FSM data is empty and `contact_id` is missing. Mitigation: every cancel_to closure that renders a sub-card MUST `state.update_data(contact_id=entity_id); state.set_state(CardSG.viewing)` BEFORE rendering. Codify this in `coke_start_picker.py` and the corresponding cancel closures in Tasks 11-13.

Add to `_make_cancel_to`:

```python
async def cancel_to(bot, tid, thread_id, entity_id, msg_id, *, state: FSMContext):
    await state.update_data(contact_id=entity_id)
    await state.set_state(CardSG.viewing)
    ...
```

But `cancel_to` doesn't receive `state`. We must access it via `Dispatcher` machinery — not clean. Cleaner: extend `CancelTo` AGAIN to also receive FSMContext. Or, accept the cost and re-fetch state inside the closure via `Dishka`/`storage` from outside.

> **PM-S4-3 — `cancel_to` needs FSMContext access OR we restructure.** Three options:
>
> 1. Extend `CancelTo = Callable[[Bot, int, int, int, int, FSMContext], ...]` — yet another contract change.
> 2. Don't clear FSM data on cancel — change `libs/flows/` cancel handlers to `state.set_state(None)` instead of `state.clear()` (preserves `contact_id` data). This is a 2-line change in two files.
> 3. Re-write `contact_id` from sub-card render — every render_sub_period/coke call also writes `state.update_data(contact_id=...)`. Verbose.
>
> **Decision:** **Option 2** — change `state.clear()` → `state.set_state(None)` in `_on_cancel` of both `libs/flows/text_input_llm.py` and `libs/flows/date_picker.py`. PM-S3-4 (clear BEFORE on_save) stays unchanged for save paths; only cancel path changes. Net effect: cancel preserves data (including `contact_id`), state goes to None. Subsequent sub-card click reads `contact_id` from state.get_data() correctly. Then the dispatcher's `state.set_state(CardSG.viewing)` step (which is already missing — sub-card buttons assume CardSG.viewing was preserved) becomes important. Add explicit `await state.set_state(CardSG.viewing)` to every cancel_to closure that returns to a sub-card or main card.

Update Tasks 9, 10, 11, 12, 13 cancel-to closures accordingly. Add this fix to Task 9.1.5 alongside the `entity_id` extension.

- [ ] **Step 10.2: Tests + commit**

Mirror Task 9 test patterns. Run `pytest`. Commit:

```bash
git commit -m "feat(s4): coke_start DatePicker + PM-S4 cancel preserves FSM data"
```

---

## Task 11: DatePickerFlow — period reschedule (sub-period [📅 Перенести])

**Why now:** Same shape as Task 10 but on `[📅 Перенести]` from sub-period. On select → `PeriodService.reschedule_waiting`. Cancel returns to sub-period unchanged.

**Files:**
- Create: `potential/features/potential_pipeline/handlers/track_a/period_reschedule_picker.py`
- Create test.

- [ ] **Step 11.1-3: Implement + test + commit**

Same patterns as Task 10. `entry_filter = PeriodSub.filter(F.action == PeriodSubAction.WAITING_RESCHEDULE)`. `on_selected` body:

```python
async def on_selected(bot, tid, thread_id, entity_id, entry_msg_id, chosen):
    card = await card_fetcher.fetch_card(contact_id=entity_id, telegram_id=tid)
    prev_id = card.track_a.waiting_event_id
    if prev_id is None:
        logger.warning("reschedule_no_active_waiting", ...)
        return
    await reschedule.reschedule_waiting(
        contact_id=entity_id, telegram_id=tid,
        previous_event_id=prev_id, new_expected_date=chosen,
    )
    card2 = await card_fetcher.fetch_card(...)
    await render_sub_period(bot, tid, contact=card2.contact, state=card2.track_a, msg_id=entry_msg_id)
```

Cancel returns to sub-period (same as Task 10).

```bash
git commit -m "feat(s4): period_reschedule DatePicker"
```

---

## Task 12: TextInputWithLLMFlow — period cancel (sub-period [❌ Отменить])

**Why now:** First text-input flow. Mirrors the S3 `TextInputWithLLMFlow` constructor with a `PeriodCanceller` save callback.

**Files:**
- Create: `potential/features/potential_pipeline/handlers/track_a/period_cancel_flow.py`
- Create test.

- [ ] **Step 12.1: Implement**

```python
"""TextInputWithLLMFlow instance for [❌ Отменить] from sub-period."""

from __future__ import annotations

from aiogram import Bot, F, Router
from aiogram.fsm.state import State, StatesGroup

from libs.flows.text_input_llm import (
    SaveContext,
    TextInputLLMConfig,
    create_text_input_llm_router,
)
from potential.features.potential_pipeline.callbacks import (
    PeriodSub,
    PeriodSubAction,
)
from potential.features.potential_pipeline.render.main_card import (
    fire_and_forget_card_render,
)
from potential.features.potential_pipeline.render.sub_period import (
    render_sub_period,
)
from potential.features.potential_pipeline.states import CardSG
from potential.features.potential_pipeline.templates.period_templates import (
    PeriodCancelTemplates,
)
from potential.services.protocols import (
    CardFetcher,
    LLMNormalizer,
    PeriodCanceller,
)


class PeriodCancelSG(StatesGroup):
    waiting_input = State()
    waiting_confirm = State()
    waiting_manual = State()
    waiting_manual_confirm = State()


def _make_on_save(
    *, canceller: PeriodCanceller, card_fetcher: CardFetcher,
):
    async def on_save(ctx: SaveContext) -> None:
        # Re-fetch card to find waiting_event_id.
        card = await card_fetcher.fetch_card(
            contact_id=ctx.entity_id, telegram_id=ctx.telegram_id,
        )
        prev = card.track_a.waiting_event_id
        if prev is None:
            return
        await canceller.cancel_waiting_period(
            contact_id=ctx.entity_id, telegram_id=ctx.telegram_id,
            previous_event_id=prev,
            reason_ru=ctx.reason_ru, reason_uz=ctx.reason_uz,
            original_lang=ctx.original_lang,
            normalized_by_llm=ctx.normalized_by_llm,
        )
        # Re-render main card (now CLOSED_NEGATIVE).
        card2 = await card_fetcher.fetch_card(
            contact_id=ctx.entity_id, telegram_id=ctx.telegram_id,
        )
        # cancel_to will set CardSG.viewing on its own; here we need to do it manually
        # because on_save fires on the success path (not cancel_to).
        fire_and_forget_card_render(
            # Bot is not in SaveContext — this is a known gap; either extend
            # SaveContext (yet another contract bump) OR receive bot via the
            # closure. Choose the latter — pass bot through the closure:
            ...  # see PM-S4-4 below
        )
    return on_save
```

> **PM-S4-4 — `SaveContext` lacks `bot`.** Same fix shape as PM-S4-1: either extend the dataclass (tightly couples libs/flows to sending), or take `bot: Bot` as a closure parameter on `_make_on_save(bot, ...)` factory. **Decision:** factory-injects `bot` is cleaner — keeps `libs/flows/` Telegram-render-free except for edits via injected callbacks. Build the closure inside `build_router(bot, ...)` and pass `bot` as a closure parameter.
>
> Cleaner: pass a `render_main_card_async(telegram_id, msg_id, contact_id) -> None` partial built at module load. Since `bot` is APP-scoped from Dishka, `build_router(bot=..., ...)` fits.

Final shape:

```python
def build_router(
    *,
    bot: Bot,
    canceller: PeriodCanceller,
    card_fetcher: CardFetcher,
    llm: LLMNormalizer,
) -> Router:
    return create_text_input_llm_router(
        TextInputLLMConfig(
            states=PeriodCancelSG,
            entry_filter=PeriodSub.filter(F.action == PeriodSubAction.WAITING_CANCEL),
            prompt_text=lambda tid, cid, lang: _text(PeriodCancelTemplates.prompt()),
            confirm_text=lambda tid, cid, lang, original, normalized:
                _text(PeriodCancelTemplates.confirm(original=original, normalized=normalized)),
            manual_prompt_text=lambda tid, cid, lang:
                _text(PeriodCancelTemplates.manual_prompt()),
            llm_failed_text=lambda tid, cid, lang, original, normalized:
                _text(PeriodCancelTemplates.llm_failed(original=original)),
            on_save=_make_on_save(bot=bot, canceller=canceller, card_fetcher=card_fetcher),
            cancel_to=_make_cancel_to(card_fetcher=card_fetcher),
            btn_save_label=PeriodCancelTemplates.btn_save(),
            btn_edit_label=PeriodCancelTemplates.btn_edit(),
            btn_cancel_label=PeriodCancelTemplates.btn_cancel(),
        ),
        llm=llm,
    )


async def _text(s: str) -> str:  # tiny adapter — TextInputLLMConfig expects awaitable strs
    return s
```

- [ ] **Step 12.2: Tests + commit**

```bash
git commit -m "feat(s4): period_cancel TextInputWithLLMFlow + cancel_to round-trip"
```

---

## Task 13: TextInputWithLLMFlow — coke stop (sub-coke [❌ Перестала пить])

**Why now:** Mirrors Task 12 with `CokeStopper` save callback. Returns to sub-coke on cancel; main card on save.

**Files:** mirror Task 12 structure (`coke_stop_flow.py`).

- [ ] **Step 13.1-3: Implement + test + commit**

`entry_filter = PeriodSub.filter(F.action == PeriodSubAction.COKE_STOP)`. `on_save` reads `coke_event_id` from `track_a` for `previous_event_id`. Cancel renders sub-coke.

```bash
git commit -m "feat(s4): coke_stop TextInputWithLLMFlow"
```

---

## Task 14: Single-event handlers (sub-card backs + finish coke)

**Why now:** Three buttons need NO flow — they're one-shot callbacks. `[◀ Назад]` from each sub-card just re-renders the main card. `[✅ Закончила курс]` calls `PeriodService.finish_coke` (single append) then re-renders.

**Files:**
- Create: `potential/features/potential_pipeline/handlers/track_a/sub_card_buttons.py`
- Create test.

- [ ] **Step 14.1: Implement**

```python
"""Non-flow sub-card actions: WAITING_BACK, COKE_BACK, COKE_FINISH."""

from __future__ import annotations

import structlog
from aiogram import F, Router, flags
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery
from aiogram.utils.callback_answer import CallbackAnswer
from dishka.integrations.aiogram import FromDishka, inject

from potential.features.potential_pipeline.callbacks import (
    PeriodSub,
    PeriodSubAction,
)
from potential.features.potential_pipeline.render.main_card import (
    fire_and_forget_card_render,
)
from potential.features.potential_pipeline.states import CardSG
from potential.services.protocols import CardFetcher, CokeFinisher

logger = structlog.get_logger(__name__)


async def handle_waiting_back(
    callback: CallbackQuery,
    state: FSMContext,
    *,
    card_fetcher: CardFetcher,
) -> None:
    assert callback.from_user is not None and callback.bot is not None
    data = await state.get_data()
    contact_id = int(data["contact_id"])
    msg_id = callback.message.message_id  # type: ignore[union-attr]
    card = await card_fetcher.fetch_card(
        contact_id=contact_id, telegram_id=callback.from_user.id,
    )
    fire_and_forget_card_render(
        callback.bot, callback.from_user.id, card, msg_id=msg_id,
    )
    logger.info(
        "track_a_back_to_main_from_waiting",
        telegram_id=callback.from_user.id, contact_id=contact_id,
    )


async def handle_coke_back(
    callback: CallbackQuery,
    state: FSMContext,
    *,
    card_fetcher: CardFetcher,
) -> None:
    # Identical to handle_waiting_back — sub-card identity inferred by entry callback.
    await handle_waiting_back(callback, state, card_fetcher=card_fetcher)


async def handle_finish_coke(
    callback: CallbackQuery,
    state: FSMContext,
    *,
    card_fetcher: CardFetcher,
    finisher: CokeFinisher,
) -> None:
    assert callback.from_user is not None and callback.bot is not None
    data = await state.get_data()
    contact_id = int(data["contact_id"])
    telegram_id = callback.from_user.id
    msg_id = callback.message.message_id  # type: ignore[union-attr]

    card = await card_fetcher.fetch_card(
        contact_id=contact_id, telegram_id=telegram_id,
    )
    prev = card.track_a.coke_event_id
    if prev is None:
        logger.warning(
            "finish_coke_no_active_coke",
            telegram_id=telegram_id, contact_id=contact_id,
        )
        return
    await finisher.finish_coke(
        contact_id=contact_id, telegram_id=telegram_id, previous_event_id=prev,
    )
    card2 = await card_fetcher.fetch_card(
        contact_id=contact_id, telegram_id=telegram_id,
    )
    fire_and_forget_card_render(
        callback.bot, telegram_id, card2, msg_id=msg_id,
    )


def create_period_sub_card_router() -> Router:
    router = Router(name="potential_pipeline_track_a_sub_buttons")

    # These handlers don't set dynamic popup text → use CallbackAnswerMiddleware
    # default auto-answer (pre=True). No @flags.callback_answer needed.

    @router.callback_query(PeriodSub.filter(F.action == PeriodSubAction.WAITING_BACK))
    @inject
    async def _waiting_back(
        callback: CallbackQuery,
        state: FSMContext,
        card_fetcher: FromDishka[CardFetcher],
    ) -> None:
        await handle_waiting_back(callback, state, card_fetcher=card_fetcher)

    @router.callback_query(PeriodSub.filter(F.action == PeriodSubAction.COKE_BACK))
    @inject
    async def _coke_back(
        callback: CallbackQuery,
        state: FSMContext,
        card_fetcher: FromDishka[CardFetcher],
    ) -> None:
        await handle_coke_back(callback, state, card_fetcher=card_fetcher)

    @router.callback_query(PeriodSub.filter(F.action == PeriodSubAction.COKE_FINISH))
    @inject
    async def _coke_finish(
        callback: CallbackQuery,
        state: FSMContext,
        card_fetcher: FromDishka[CardFetcher],
        finisher: FromDishka[CokeFinisher],
    ) -> None:
        await handle_finish_coke(
            callback, state,
            card_fetcher=card_fetcher, finisher=finisher,
        )

    return router
```

- [ ] **Step 14.2: Tests + commit**

```bash
git commit -m "feat(s4): single-event sub-card handlers (back, finish coke)"
```

---

## Task 15: `track_a/__init__.py` — assemble + register all sub-routers

**Why now:** All flow modules ship; we wire them into the parent `potential_pipeline` router via a single `register_all`.

- [ ] **Step 15.1: Implement**

```python
"""Track A handler assembly.

Routers registered in order:
1. Dispatcher (PotCard.PERIOD click — emits enter_period_picker for empty/closed)
2. Sub-card single-event buttons (back, finish_coke)
3. Coke start picker (entry_filter = PeriodSub.WAITING_START_COKE)
4. Period reschedule picker (entry_filter = PeriodSub.WAITING_RESCHEDULE)
5. Period cancel TextInput flow (entry_filter = PeriodSub.WAITING_CANCEL)
6. Coke stop TextInput flow (entry_filter = PeriodSub.COKE_STOP)
7. Period waiting picker (entered explicitly, no entry_filter)
"""

from __future__ import annotations

from aiogram import Router
from dishka import AsyncContainer

from potential.features.potential_pipeline.handlers.track_a.coke_start_picker import (
    build_router as build_coke_start_router,
)
from potential.features.potential_pipeline.handlers.track_a.coke_stop_flow import (
    build_router as build_coke_stop_router,
)
from potential.features.potential_pipeline.handlers.track_a.dispatcher import (
    create_period_dispatcher_router,
)
from potential.features.potential_pipeline.handlers.track_a.period_cancel_flow import (
    build_router as build_period_cancel_router,
)
from potential.features.potential_pipeline.handlers.track_a.period_reschedule_picker import (
    build_router as build_period_reschedule_router,
)
from potential.features.potential_pipeline.handlers.track_a.period_waiting_picker import (
    build_router as build_period_waiting_router,
    enter_period_picker,
)
from potential.features.potential_pipeline.handlers.track_a.sub_card_buttons import (
    create_period_sub_card_router,
)


async def register_all(parent: Router, container: AsyncContainer) -> None:
    """Resolve the cross-cutting deps once, build all flow routers, attach.

    `container` is the APP-scope Dishka container — passed via `setup()` in
    potential_pipeline/__init__.py.
    """
    # Resolve APP-scoped Bot + LLM + APP-scoped helpers.
    from aiogram import Bot

    from potential.services.protocols import (
        CardFetcher, CokeFinisher, CokeStartTransition, CokeStopper,
        LLMNormalizer, PeriodCanceller, PeriodReschedule, PeriodWaitingSaver,
    )

    bot = await container.get(Bot)
    llm = await container.get(LLMNormalizer)

    # NOTE: REQUEST-scope deps (PeriodService) cannot be resolved at startup.
    # Instead, build_router takes Protocols at REQUEST scope via `FromDishka`
    # in inner @inject wrappers. Refactor: each picker module's `build_router`
    # only takes APP-scope deps (bot, llm). REQUEST-scope deps (saver, canceller,
    # finisher, transition, reschedule, stopper, card_fetcher) injected at
    # handler invocation time via `FromDishka`. Update call sites accordingly.

    parent.include_router(
        create_period_dispatcher_router(enter_period_picker=enter_period_picker),
    )
    parent.include_router(create_period_sub_card_router())
    parent.include_router(build_coke_start_router())
    parent.include_router(build_period_reschedule_router())
    parent.include_router(build_period_cancel_router(bot=bot, llm=llm))
    parent.include_router(build_coke_stop_router(bot=bot, llm=llm))
    parent.include_router(build_period_waiting_router())
```

> **Refactor note:** Earlier task drafts (10-13) showed `build_router(*, transition=..., card_fetcher=...)` taking REQUEST-scope deps explicitly. That's wrong — REQUEST-scope deps live per-update. The correct pattern: `build_router` only takes APP-scope deps (`bot`, `llm`). Inside the constructor's handlers, REQUEST-scope deps are pulled from `Dishka` via `FromDishka` parameters on `@inject`-wrapped callbacks. Refactor each `build_router` accordingly during execution.

- [ ] **Step 15.2: Wire into `potential_pipeline/__init__.py`**

Add to `setup()`:

```python
from potential.features.potential_pipeline.handlers import track_a as _track_a

async def setup(container: AsyncContainer) -> Router:
    router = Router(...)
    ...
    await _track_a.register_all(router, container)
    return router
```

Adjust `auto_discover` signature if it doesn't already pass the container.

- [ ] **Step 15.3: Run quick suite + commit**

```bash
git commit -m "feat(s4): assemble track_a routers + wire into potential_pipeline"
```

---

## Task 16: Scenario E2E tests via `MockTelegramBot`

**Why now:** Unit tests cover state + service + render in isolation. Scenarios cover the multi-step trainee journey end-to-end through the real Dispatcher with mocked DB+LLM. Catches handler-wiring drift that unit tests miss.

**Files:**
- Create: `tests/potential/scenarios/__init__.py`
- Create: `tests/potential/scenarios/test_track_a_full_cycle.py`

- [ ] **Step 16.1: Implement scenario harness shared across the 4 cycles**

```python
"""Phase S4 Track A E2E scenarios via MockTelegramBot.

Scenarios:
A) Full cycle: open card → [⏳ Месячные] → pick date → [💊 Пьёт коки]
   → pick start → [✅ Закончила курс] → main card shows CLOSED_SUCCESS line.
B) Cancel waiting: open card → [⏳ Месячные] → pick → click sub-card
   → [❌ Отменить] → write reason → ✅ → main card shows CLOSED_NEGATIVE
   (period_cancelled).
C) Stop coke: cycle into COKE_ACTIVE → [❌ Перестала пить] → reason → ✅
   → main card shows CLOSED_NEGATIVE (stopped_coke).
D) Reschedule: waiting → [📅 Перенести] → new date → sub-card now shows
   "(перенесено 1 раз)".

All scenarios:
- Use `PotentialMockHolder` from tests/potential/conftest.py with a fresh
  per-scenario `period_service` AsyncMock.
- Use real `aiogram.Dispatcher` + `MemoryStorage` so handler wiring is exercised.
- Use the S2 `MockTelegramBot` (FakeTelegramServer) — verifies the rendered
  text + keyboard match expectations after each action.
"""
```

(Full test code: ~400 lines, one scenario per fixture. Detailed below.)

Detailed scenario A:

```python
@pytest.mark.asyncio
async def test_scenario_a_full_cycle(
    potential_mocks, mock_bot, mock_dp, fresh_storage,
) -> None:
    # Arrange: trainee on card view. card_fetcher returns track_a EMPTY initially.
    contact = make_contact(id=42, name="Test User")
    initial_card = make_card(contact=contact, track_a_kind=TrackStateKind.EMPTY)
    potential_mocks.card_fetcher.fetch_card = AsyncMock(side_effect=[
        initial_card,
        # After save_waiting_period:
        make_card(contact=contact, track_a=PeriodTrackState(
            kind=TrackStateKind.WAITING_PERIOD,
            expected=date(2026, 4, 25), waiting_event_id=7,
        )),
        # Inside coke-start picker on_selected re-fetch:
        make_card(contact=contact, track_a=PeriodTrackState(
            kind=TrackStateKind.WAITING_PERIOD,
            expected=date(2026, 4, 25), waiting_event_id=7,
        )),
        # After complete_and_schedule:
        make_card(contact=contact, track_a=PeriodTrackState(
            kind=TrackStateKind.COKE_ACTIVE,
            coke_start=date(2026, 4, 25), coke_day=1, coke_event_id=9,
        )),
        # Inside finish_coke handler re-fetch:
        make_card(contact=contact, track_a=PeriodTrackState(
            kind=TrackStateKind.COKE_ACTIVE,
            coke_start=date(2026, 4, 25), coke_day=21, coke_event_id=9,
        )),
        # After finish_coke:
        make_card(contact=contact, track_a=PeriodTrackState(
            kind=TrackStateKind.CLOSED_SUCCESS,
            coke_start=date(2026, 4, 25),
            closed_at=date(2026, 5, 15),
            coke_total_days=21,
            closed_reason_code="coke_course_finished",
        )),
    ])
    potential_mocks.period_service.save_waiting_period = AsyncMock(return_value=7)
    potential_mocks.period_service.start_coke_from_waiting = AsyncMock(return_value=(8, 9))
    potential_mocks.period_service.finish_coke = AsyncMock(return_value=30)

    # Set FSM: card view, contact_id=42
    fsm = make_fsm(fresh_storage, telegram_id=99, thread_id=7)
    await fsm.update_data(contact_id=42)
    await fsm.set_state(CardSG.viewing)

    # Act 1: click [⏳ Месячные]
    await mock_bot.click_callback(
        chat_id=99, message_id=555, data=PotCard(action=CardAction.PERIOD).pack(),
    )
    # Assert: edit_message called with calendar markup; FSM state = PeriodWaitingPickerSG.waiting_date.

    # Act 2: select date 25.04.2026
    await mock_bot.click_callback(
        chat_id=99, message_id=555,
        data=SimpleCalendarCallback(act="DAY", year=2026, month=4, day=25).pack(),
    )
    # Assert: period_service.save_waiting_period called with expected_date=date(2026,4,25)
    potential_mocks.period_service.save_waiting_period.assert_awaited_once_with(
        contact_id=42, telegram_id=99, expected_date=date(2026, 4, 25),
    )
    # Main card re-rendered (fire-and-forget — drain pending).

    # Act 3: click [⏳ Месячные] again (now WAITING_PERIOD → opens sub-period)
    await mock_bot.click_callback(...)

    # Act 4: click [💊 Пьёт коки]
    await mock_bot.click_callback(
        chat_id=99, message_id=555,
        data=PeriodSub(action=PeriodSubAction.WAITING_START_COKE).pack(),
    )
    # Calendar shown.

    # Act 5: select start_date 25.04
    await mock_bot.click_callback(
        chat_id=99, message_id=555,
        data=SimpleCalendarCallback(act="DAY", year=2026, month=4, day=25).pack(),
    )
    potential_mocks.period_service.start_coke_from_waiting.assert_awaited_once()

    # Act 6: open card → COKE_ACTIVE → [✅ Закончила курс]
    await mock_bot.click_callback(...)  # PERIOD click → sub-coke render
    await mock_bot.click_callback(
        chat_id=99, message_id=555,
        data=PeriodSub(action=PeriodSubAction.COKE_FINISH).pack(),
    )
    potential_mocks.period_service.finish_coke.assert_awaited_once_with(
        contact_id=42, telegram_id=99, previous_event_id=9,
    )

    # Final assert: main card text contains "💊✅ Пила коки 25.04.2026–15.05.2026 (21 день)"
```

Other scenarios (B, C, D) are mechanical mirrors with different button sequences.

- [ ] **Step 16.2: Run scenarios**

Run: `uv run pytest tests/potential/scenarios/test_track_a_full_cycle.py -x -v`
Expected: PASS (4/4 scenarios).

- [ ] **Step 16.3: Commit**

```bash
git commit -m "test(s4): E2E scenarios for full Track A cycle (4 scenarios)"
```

---

## Task 17: Spec + rules updates (per project rule 1.1)

**Why now:** Code is done; now reconcile docs. Per rule 1.1 ("specs are truth for business logic, code/specs must match before phase complete"), audit each spec file against implementation.

**Files:**
- Modify: `docs/potential/period-flow.md`
- Modify: `docs/potential/main-card.md`
- Modify: `docs/potential/db-schema.md`
- Modify: `docs/potential/architecture.md`
- Modify: `.claude/rules/project-structure.md`
- Modify: `.claude/rules/dependency-injection.md`
- Modify: `.claude/rules/handlers.md`
- Modify: `.claude/rules/development-plan.md`

- [ ] **Step 17.1: `period-flow.md` audit**

Read the file end-to-end. Verify EVERY string in screenshots matches what `build_track_a_line` / `PeriodWaitingTemplates` / `CokeActiveTemplates` actually emit. Verify HintTable rules match the file's "💡 / ⏰ / ⚠️ / 🔴" tables. If any drift — **edit the spec to match the code** OR **edit the code to match the spec** depending on which is the business intent (ask in PR if unclear; default to spec).

- [ ] **Step 17.2: `main-card.md` audit**

Verify "Все состояния трека А" table (8 rows) matches `build_track_a_line` output for every state. Verify "Правило иконки" matches behaviour (`⏳` vs `⏳⚠️`).

- [ ] **Step 17.3: `db-schema.md` audit**

For each event type Track A writes (`action_scheduled`, `action_extended`, `action_completed`, `action_cancelled`), verify payload examples match what `PeriodService` produces. Note that the file's "old names" warning at line 86-100 already disclaims `reason`/`lang` vs `reason_ru`/`reason_uz`/`original_lang` — verify Track A payloads use the new shape.

- [ ] **Step 17.4: `architecture.md`**

Mark S4 DONE in §17. Add one-line note in §3.2 confirming `compute_track_a` is now production code (S2 stub gone).

- [ ] **Step 17.5: `.claude/rules/project-structure.md`**

Add 8 new files under `potential/features/potential_pipeline/handlers/track_a/`, the 3 new render files (`sub_period.py`, `sub_coke.py`, `track_a_line.py`), `period_service.py` + provider, and the new test files under `tests/potential/`.

- [ ] **Step 17.6: `.claude/rules/dependency-injection.md`**

Add §22:

```
22. **PeriodServiceProvider (Phase S4)** — `potential/providers/period_service.py`: REQUEST scope, `PeriodService → AnyOf[PeriodService, PeriodWaitingSaver, CokeStartTransition, PeriodReschedule, PeriodCanceller, CokeFinisher, CokeStopper]`. 1 dep (`EventWriter`). Six narrow Protocols on `period_service`'s public methods (one per use-case, ISP); handlers inject only the slice they need.
```

- [ ] **Step 17.7: `.claude/rules/handlers.md`**

Add §34:

```
34. **Track A handler patterns (Phase S4)** — dispatcher (`handlers/track_a/dispatcher.py`) routes `PotCard.PERIOD` by `track_a.kind`: empty/CLOSED_* → `enter_period_picker` (DatePickerFlow), WAITING_PERIOD → `render_sub_period`, COKE_ACTIVE → `render_sub_coke`. Sub-card buttons (`PeriodSub` callback) keep ≤4 DI deps each (`session`, `card_fetcher`, optional `service Protocol`, `state`). Flow `on_save` callbacks NEVER touch the repo directly — they go through `PeriodService` (services-as-orchestrators rule). `cancel_to` closures restore `CardSG.viewing` FSM state explicitly so subsequent sub-card clicks find `contact_id` in FSM data (PM-S4-3).
```

- [ ] **Step 17.8: `.claude/rules/development-plan.md`**

Move Phase S4 description out of "Pending" → "Completed".

- [ ] **Step 17.9: Run full suite, /lint, commit**

Run: `uv run pytest tests/call_bot/ tests/libs/ tests/potential/ -x -q`
Expected: PASS.

```bash
git add docs/potential/ .claude/rules/
git commit -m "docs(s4): sync specs + rules for Phase S4 completion"
```

---

## Task 18: Post-work command sequence (per CLAUDE.md mandatory order)

Per CLAUDE.md "Post-work command sequence":

- [ ] **Step 18.1: `/lint`** — ruff + mypy + PyCharm diagnostics. Fix all issues. Run `uv run ruff check . --fix`, `uv run ruff format .`, `uv run mypy potential/ libs/flows/`.

- [ ] **Step 18.2: `/test-quality`** — hypothesis property + manual mutation analysis. Spot mutations: drop `state.set_state(CardSG.viewing)` in cancel closure (test must catch — sub-card click after cancel reads contact_id=None and warns). Drop `previous_event_id` from `PeriodService.cancel_waiting_period` payload (test must catch via assertion on payload dict).

- [ ] **Step 18.3: `/audit`** — complexity, dead code, security, typing, error handling. Verify `PeriodService` methods avoid swallowed exceptions; verify no PII in logs (only `contact_id`/`telegram_id` in `logger.info(...)`).

- [ ] **Step 18.4: `/pr-review-toolkit:review-pr`** — multi-agent diff review. Address all critical/high issues.

- [ ] **Step 18.5: `/commit`** — final commit if changes from steps 18.1-18.4.

- [ ] **Step 18.6: `/progress`** — append Phase S4 entry to `PROGRESS.md` mirroring the S2/S3 format (Created files, Modified files, How It Works, Key Decisions, Observability, Test Results).

---

## Self-Review Checklist (run before handoff)

**Spec coverage:**
- [ ] Each of the 11 subtasks from `development-plan.md` Phase S4 is covered by a numbered task in this plan.
- [ ] All 8 main-card Track A states from `main-card.md §"Все состояния трека А"` rendered by `build_track_a_line` (verified by 12-test snapshot file).
- [ ] All event payloads from `db-schema.md` (Track A subset) emitted by `PeriodService` (verified by 6 service tests).
- [ ] All flows from `period-flow.md` wired (waiting picker, coke start, перенести, отменить, перестала) — 5 routers.
- [ ] Bilingual UI mandatory (S0 §0): every templates file has UZ-branch test (Tasks 4, 6).

**Type consistency:**
- [ ] `OnSelected` signature change in Task 3 propagates to Tasks 9-13 closures.
- [ ] `cancel_to` signature change in Task 9.1.5 propagates to Tasks 9-13 closures.
- [ ] `PeriodTrackState` field names (`waiting_event_id`, `coke_event_id`, `coke_total_days`, `closed_reason_code`) match between Task 2 (model) and Tasks 9-14 (handlers reading them).
- [ ] `EventType` + `ReasonCode` values match between Task 1 (enum) and Task 7 (`PeriodService` payload construction).
- [ ] `PeriodSubAction` 7 members match between Task 5 (callback def) and Tasks 9-14 (entry filters).

**Placeholder scan:**
- [ ] No `TODO`, `TBD`, `implement later` strings in any task body.
- [ ] No "Similar to Task N" — every task has full code.
- [ ] No "add appropriate error handling" — every except is named (TelegramAPIError, ContactNotFoundError, asyncpg.PostgresError, ConnectionError, TimeoutError).

**Pre-mortem hardening (added inline as PM-S4-1..10):**
- [ ] PM-S4-1: `cancel_to` extended with `entity_id` (Task 9.1.5).
- [ ] PM-S4-2: sub-card cancel restores `CardSG.viewing` (Tasks 10-13 cancel closures).
- [ ] PM-S4-3: `state.clear()` → `state.set_state(None)` on cancel paths in `libs/flows/` (Task 9.1.5).
- [ ] PM-S4-4: `bot` injected via factory closure into TextInputWithLLMFlow `on_save` (Tasks 12, 13).
- [ ] PM-S4-5: `ForeignKeyViolationError` on archived-contact race — accepted; middleware logs (no handler try/except).
- [ ] PM-S4-6: `ContactNotFoundError` on card-fetch race — accepted; middleware logs (no handler try/except).
- [ ] PM-S4-7: `complete_and_schedule` event-append ordering — docstring + integration test (Task 16.5).
- [ ] PM-S4-8: scattered JSONB payload key typos — exact-dict asserts in unit tests + deferred TypedDict family.
- [ ] PM-S4-9: `compute_track_a` chronological-order assumption — docstring on `get_for_contact` + integration test (Task 16.5).
- [ ] PM-S4-10: date-arithmetic Asia/Tashkent assumption — service docstring + unit test patching `business_today`.

**Execution order (dependency graph):**
- Task 0 (preflight) → Task 1 (enums) → Task 2 (compute_track_a)
- Task 3 (DatePicker entity_id contract) — independent of 1-2; before any DatePicker consumer.
- Task 4 (line builder) — needs Tasks 1-2.
- Task 5 (callbacks) — independent.
- Task 6 (sub-card renderers) — needs Tasks 1-2-4-5.
- Task 7 (PeriodService) — needs Task 1.
- Task 8 (dispatcher) — needs Tasks 1-2-6.
- Task 9 (period_waiting picker) — needs Tasks 3-4-7-8.
- Task 10 (coke_start picker) — needs Tasks 3-5-6-7 + PM-S4-3 (Task 9.1.5).
- Task 11 (period_reschedule picker) — needs Tasks 3-5-6-7 + Task 9.1.5.
- Task 12 (period_cancel flow) — needs Tasks 5-6-7 + Task 9.1.5.
- Task 13 (coke_stop flow) — needs Tasks 5-6-7 + Task 9.1.5.
- Task 14 (single-event handlers) — needs Tasks 5-7-8.
- Task 15 (assemble routers) — needs Tasks 8-14.
- Task 16 (E2E scenarios) — needs Task 15.
- Task 17 (specs + rules) — last.
- Task 18 (post-work) — last.

