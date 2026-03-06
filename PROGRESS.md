# Progress
*(Phases 1–22 archived — see git history for details)*

*(Phase 23–24, Performance/Patterns/Idioms audits archived — see git history)*

## Phase 25: Trainee UX & Reliability (06308af, db769d6)
**Date:** 2026-03-05
**Goal:** Improve trainee dialog UX: middleware fixes, batch list UI, stateful call flow, /start protection, contact-not-found handling, onboarding screen.
### Created Files
| File | Purpose |
|------|---------|
| `call_bot/features/trainee/dialog/windows/onboarding.py` | Onboarding window: `onboarding_getter()` persists `manager_id`/`sip_line` to `dialog_data`, returns instruction text. `on_understood()` switches to `batch_list`. Button: "✅ Понятно" |
| `tests/features/test_onboarding.py` | 5 tests: instruction text, manager_id/sip_line persistence, no-manager skip, button switch |
### Deleted Files
| File | Reason |
|------|--------|
| `call_bot/features/trainee/handlers/help.py` | Replaced by onboarding window (instruction shown on every /start) |
| `tests/features/manager/test_help_handler.py` | Handler deleted |
| `tests/templates/test_bot_description.py` | `set_my_commands` removed — no command menu |
### Changed Files
| File | What changed |
|------|-------------|
| `call_bot/features/trainee/middleware/access.py` | **25.1:** Added CBQ handling — `CallbackQuery` checks only `_denied` cache (no DB). `_deny()` accepts `Message \| CallbackQuery`, responds with popup for CBQ. Blocks deactivated trainees from clicking dialog buttons |
| `call_bot/features/topic/middleware/topic_access.py` | **25.1:** CBQ cached denial — `callback.answer(text, show_alert=True)` instead of silent return |
| `call_bot/features/topic/handlers/trainee_list.py` | **25.1:** `get_all()` filtered to `role == ManagerRole.TRAINEE` — owner no longer visible in trainee list (prevents self-deactivation → 24h lockout) |
| `call_bot/features/trainee/dialog/windows/batch_list.py` | **25.2:** `Group(width=3)` for 3-column button layout. Header with progress: "📋 Контакты (3/10 обработано):" |
| `call_bot/features/trainee/dialog/windows/contact_card.py` | **25.3:** Full call flow state machine. 4 states: INITIAL (call button), CALLING (no buttons, 60s timer), MANUAL (reached/not-reached buttons), DONE (result text). `_delayed_redraw()` via `asyncio.create_task` + `_pending: set[Task]`. **25.5:** `ContactNotFoundError` catch → "Контакт удалён" card with only back button |
| `call_bot/features/trainee/handlers/start.py` | **25.4:** Call protection: `call_initiated_at` in FSM context, blocks /start if < 120s elapsed. Batch persistence: saves batch/cursor/sip_line to FSM before RESET_STACK, restored by `batch_list_getter` |
| `call_bot/features/trainee/states.py` | **25.6:** Added `onboarding = State()` to `ManagerSG` |
| `call_bot/features/trainee/dialog/__init__.py` | **25.2/25.3/25.6:** Added onboarding Window, `Group(width=3)` on batch Select, call flow widgets with `when` conditions |
| `call_bot/features/trainee/templates.py` | Added 7 templates: `start_blocked()`, `call_in_progress()`, `call_manual_prompt()`, `contact_not_found()`, `btn_understood()`, `onboarding_instruction()`, `batch_header(done, total)` |
| `call_bot/features/trainee/types.py` | Added `call_initiated_at: NotRequired[float]` to `BatchEntry` |
| `call_bot/features/trainee/__init__.py` | Removed command menu setup (`delete_my_commands`) |
| `call_bot/features/trainee/handlers/__init__.py` | Removed help router import |
| `call_bot/templates/bot_description.py` | Removed `set_my_commands()`, `set_my_short_description()` — no command menu |
| `main.py` | Removed `set_my_commands`/`set_my_short_description` startup calls |
### How It Works
**25.1 Middleware fixes:**
- `ManagerAccessMiddleware`: CBQ from denied user → popup alert (was silently passed through)
- `TopicAccessMiddleware`: CBQ from cached denied user → popup alert (was silent return)
- Trainee list: filters `role == TRAINEE` only — owner can't appear and self-deactivate
**25.2 Batch list UI:**
- `Group(width=3)` wraps Select buttons into 3-column grid
- Header shows progress: done count / total count
**25.3 Contact card call flow:**
1. INITIAL: getter returns `show_call=True` → "📞 Позвонить" + "К списку" buttons
2. User clicks call → `on_call()` → `direct_call()` → success: store `call_initiated_at` in batch entry + FSM context, show "📞 Звонок начат..." toast, schedule 60s redraw
3. CALLING: `call_initiated_at` set, < 60s → no buttons, "⏳ Звонок..." text
4. After 60s: `_delayed_redraw()` triggers → getter returns `show_manual=True` → "✅ Дозвонилась" / "❌ Не дозвонилась"
5. DONE: webhook or manual result → `call_state` set → result text shown, only back button
6. ERROR: SIP error → toast with specific message, call button stays (can retry)
**25.4 /start protection:**
- `call_initiated_at` stored in FSM context (survives RESET_STACK)
- `/start` with active call < 120s → "⏳ Дождитесь результата" reply, dialog not reset
- `/start` with active call >= 120s → clear stale timestamp, proceed normally
- Batch saved to FSM before RESET_STACK, restored on next `batch_list_getter` call
**25.5 Contact not found:**
- `reader.get_by_id()` raises `ContactNotFoundError` → card shows "Контакт удалён", only back button
**25.6 Onboarding:**
- Every `/start` → `ManagerSG.onboarding` → instruction text + "✅ Понятно" → `switch_to(batch_list)`
- Onboarding getter persists `manager_id`/`sip_line` to dialog_data for downstream windows
### Test Results
- **657 tests pass** (32 files changed, +1948/−324 lines)
- Audit: radon average A (2.53), 0 dead code, 0 security, mypy clean, ruff clean
- Mutmut: 67% on start.py (survived: cosmetic string, boundary <=)
- Commits: 06308af (implementation), db769d6 (tests)

## Phase 26: Trainee Bugfixes + Error Handling + Structured Logging (ee5cf38)
**Date:** 2026-03-05
**Goal:** Fix 6 confirmed bugs (crashes), close 2 error handling gaps, add structured logging to all trainee and Unitalk modules. No architecture changes — all fixes follow existing patterns.
### Changed Files
| File | What changed |
|------|-------------|
| `call_bot/features/trainee/dialog/windows/contact_card.py` | **Bug 1:** Added `"result_text": ""` to `ContactNotFoundError` return dict — `Format("{result_text}", when="has_result")` crashed on missing key. **Bug 3+5:** `_record_result` and `on_call` — `middleware_data["state"]` → `.get("state")` + conditional for `bg.update()` safety. **Bug 6:** `consume_results()` wrapped in try/except, falls back to `{}` on Redis failure. **Gap 1:** Added `logger.warning("call_error", ...)` for `SipNotFoundError`, `SipNotReadyError`, `WrongPhoneError`, no sip_line. **Logging:** `contact_card_rendered`, `call_initiated_by_trainee`, `result_recorded` events |
| `call_bot/features/trainee/dialog/windows/batch_list.py` | **Bug 2:** `on_new_batch` wrapped in try/except for `BatchExhaustedError` → `callback.answer(text, show_alert=True)` toast. **Bug 6:** `consume_results()` wrapped in try/except, falls back to `{}`. Added `structlog` logger. **Logging:** `batch_loaded`, `batch_restored_from_fsm`, `new_batch_loaded` events |
| `call_bot/features/trainee/handlers/start.py` | Added `structlog` logger. **Logging:** `start_blocked_active_call`, `stale_call_cleared`, `batch_saved_to_fsm`, `start_dialog_launched` events. Assert type narrowing for `message.from_user` |
| `call_bot/webhook/unitalk.py` | **Bug 4:** `store_result()` wrapped in try/except → `logger.exception("webhook_store_failed")`, still returns 200 (prevents Unitalk retries). **Logging:** `webhook_received` (every request), `webhook_call_end` (parsed CALL_END data with contact_id, telegram_id, unitalk_state, seconds_talk) |
| `call_bot/services/unitalk_service.py` | **Gap 2:** `_handle_api_error()` now logs `unitalk_error_response` with status/body/sip BEFORE raising. `direct_call()`: logs `unitalk_request` before call, `unitalk_server_error` on 5xx (before raise_for_status), `unitalk_response` on success |
| `call_bot/services/webhook_result_store.py` | Added `structlog` logger. `store_result()` logs `result_stored` after HSET. `consume_results()` logs `results_consumed` with count after HGETALL+DEL |
| `tests/features/test_contact_card.py` | +6 tests: `TestContactCardGetterNotFoundState` (result_text key), `TestContactCardGetterRedisFailure` (consume_results fallback), `TestRecordResultFsmGuard` (no state → no crash, with state → FSM updated), `TestOnCallImplLogging` (4 tests: each business error logged) |
| `tests/features/test_batch_list.py` | +2 tests: `TestOnNewBatchLogic.test_batch_exhausted_does_not_crash`, `TestBatchListGetterRedisFailure.test_consume_results_failure_falls_back_to_empty` |
| `tests/features/test_call_result.py` | Fixed mock: `MagicMock.__getitem__` → plain dict `{"state": fsm_context}` for `.get()` compatibility |
| `tests/webhook/test_unitalk_handler.py` | +1 test: `test_returns_200_even_if_store_result_fails` (Redis down → still 200) |
| `tests/services/test_unitalk_service.py` | Updated `test_logs_call_initiation` — now expects 2 log calls (unitalk_request + unitalk_response) instead of 1 |
| `tests/scenarios/test_manager_flow.py` | +3 edge case scenarios: `test_contact_not_found_during_card_view`, `test_new_batch_exhausted_shows_alert`, `test_redis_failure_in_getter_still_renders` |
### Bugs Fixed
| Bug | Problem | Fix |
|-----|---------|-----|
| Bug 1 | `KeyError: 'result_text'` — `ContactNotFoundError` path missing key for `Format` widget | Added `"result_text": ""` to return dict |
| Bug 2 | `BatchExhaustedError` crash in `on_new_batch` | try/except → toast alert via `callback.answer(show_alert=True)` |
| Bug 3 | `_record_result` unsafe `middleware_data["state"]` during `bg.update()` | `.get("state")` + conditional |
| Bug 4 | `store_result()` Redis failure → 500 → Unitalk retries forever | try/except → log + return 200 |
| Bug 5 | `on_call` unsafe `middleware_data["state"]` during `bg.update()` | `.get("state")` + conditional |
| Bug 6 | `consume_results()` Redis failure → getter crash → dialog won't render | try/except → fall back to `{}` in both getters |
### How It Works
**Error handling pattern:** Each external call (Redis, Unitalk API) wrapped in try/except at the handling site. Log at the handling site (per "log OR raise" rule). Fall back to degraded behavior (empty dict, toast alert, return 200).
**Structured logging pattern:** `structlog.get_logger(__name__)` in each module. Business events at `info` level, recoverable errors at `warning`, unexpected at `exception`. Structured kwargs (contact_id, telegram_id, call_state) — never PII.
### Test Results
- **687 tests pass** (14 new tests + 3 edge case scenarios)
- 1 pre-existing failure: `test_config.py::test_redis_url_defaults` (unrelated)
- Commit: ee5cf38

## Phase 27: Automate Call Results + Retry (c19e88e, 8de7379)
**Date:** 2026-03-05
**Goal:** Remove manual reached/not_reached buttons. Webhook CALL_END automatically determines result via `unitalk_state`. Add "Перезвонить" retry for BUSY/NO_ANSWER/CANCEL. No polling — webhook is sufficient.
### Created Files
| File | Purpose |
|------|---------|
| `tests/features/test_retry_call.py` | 5 tests for `on_retry_impl`: resets unitalk_state/call_initiated_at, increments retry_count, preserves other entries, handles missing retry_count |
| `tests/templates/test_manager_templates.py` | 5 tests for `call_result_text`: ANSWER/BUSY/NO_ANSWER/CANCEL/unknown mapping |
### Changed Files
| File | What changed |
|------|-------------|
| `call_bot/services/webhook_result_store.py` | `CallResult.call_state` → `unitalk_state: str`. `store_result()` param `call_state` → `unitalk_state` |
| `call_bot/services/protocols.py` | `WebhookResultWriter.store_result()` param `call_state` → `unitalk_state` |
| `call_bot/features/trainee/types.py` | `BatchEntry`: `call_state` → `unitalk_state`, added `retry_count: NotRequired[int]` |
| `call_bot/webhook/unitalk.py` | Removed `_ANSWER_STATE`/`_map_call_state()`. Passes raw `payload.call.state` as `unitalk_state` — no mapping at webhook level |
| `call_bot/features/trainee/templates.py` | **Removed:** `call_manual_prompt()`, `btn_reached()`, `btn_not_reached()`, `call_result_not_reached()`. **Added:** `call_result_busy()`, `call_result_no_answer()`, `call_result_cancel()`, `call_result_unknown()`, `btn_retry_call()`. **Updated:** `status_icon()` — ANSWER/BUSY→✅, others→📵. `call_result_text()` — maps by `unitalk_state` |
| `call_bot/features/trainee/dialog/windows/contact_card.py` | **Major rewrite.** Removed: `_CALL_TIMEOUT`, `_delayed_redraw()`, `_record_result()`, `on_reached()`, `on_not_reached()`, `REACHED_BUTTON`, `NOT_REACHED_BUTTON`. Added: `_RETRYABLE_STATES`, `_MAX_RETRIES=2`, `on_retry_impl()` + `on_retry()` + `RETRY_BUTTON`. Getter reads `unitalk_state` + `retry_count`, returns `show_retry` flag. `time.monotonic()` → `time.time()` |
| `call_bot/features/trainee/dialog/__init__.py` | Replaced `REACHED_BUTTON`/`NOT_REACHED_BUTTON` with `RETRY_BUTTON` |
| `call_bot/features/trainee/dialog/windows/batch_list.py` | All `call_state` → `unitalk_state` |
| `call_bot/features/trainee/handlers/start.py` | `time.monotonic()` → `time.time()` (survives bot restart) |
| `call_bot/providers/unitalk.py` | `AnyOf` reduced to `[UnitalkService, CallInitiator]` |
| `call_bot/providers/webhook.py` | `AnyOf` reduced to `[WebhookResultStore, WebhookResultWriter, WebhookResultConsumer]` |
### How It Works
**Call result automation:**
1. Trainee clicks "Позвонить" → `on_call()` stores `call_initiated_at` in batch entry + FSM
2. Unitalk completes call → webhook CALL_END → `handle_call_end()` stores raw `unitalk_state` in Redis → `bg.update({})` triggers dialog redraw
3. Getter `contact_card_getter_impl()` consumes results from Redis, maps `unitalk_state` to card state:
   - ANSWER → DONE_REACHED: "✅ Дозвонилась (N сек)" + "К списку"
   - BUSY → DONE_RETRY: "📞 Абонент занят" + "Перезвонить" + "К списку"
   - NO_ANSWER → DONE_RETRY: "📵 Абонент не ответил" + "Перезвонить" + "К списку"
   - CANCEL → DONE_RETRY: "📵 Звонок прервался" + "Перезвонить" + "К списку"
   - Unknown → DONE_UNKNOWN: "📵 Не дозвонилась" + "К списку" (no retry)
**Retry mechanism:**
- `on_retry()` resets `unitalk_state=None`, clears `call_initiated_at`/`seconds_talk`, increments `retry_count`
- Card returns to INITIAL state → trainee can call again
- Max 2 retries per contact (`retry_count >= 2` → retry button hidden)
### Deleted (polling removal — 8de7379)
- `_await_call_result()`, `_pending`, `_POLL_INTERVAL`, `_MAX_POLL_DURATION` from contact_card.py
- `CallHistoryResult`, `check_call_history()` from unitalk_service.py
- `CallHistoryChecker`, `WebhookResultPeeker` protocols
- `peek_results()` from webhook_result_store.py
- `tests/features/test_polling_fallback.py`, `tests/services/test_unitalk_history.py`
### Test Results
- **709 tests pass** (after polling removal). Ruff clean, mypy clean, bandit clean
- Commits: c19e88e (implementation), 8de7379 (polling removal + config test fix)

## Phase 28: Retry + Error UX + Error Notifications (83b7563)
**Date:** 2026-03-06
**Goal:** Add retry on all external calls (Redis, Supabase), show SIP errors as text on card (not popups), send unhandled exceptions to error topic, remove per-manager sip_line.
### Created Files
| File | Purpose |
|------|---------|
| `db/migrations/008_drop_sip_line.sql` | `ALTER TABLE public.managers DROP COLUMN IF EXISTS sip_line;` |
| `supabase/migrations/20260306100000_drop_sip_line.sql` | Same migration for Supabase |
| `tests/services/test_retry_redis.py` | 2 tests: `store_result` retries on `ConnectionError`, `consume_results` retries on `TimeoutError` (uses `_real_stamina` fixture) |
| `docs/plans/2026-03-06-phase28-retry-error-ux.md` | Implementation plan (7 tasks) |
### Changed Files
| File | What changed |
|------|-------------|
| `call_bot/errors.py` | Added `CallError(StrEnum)` with 4 values: `SIP_NOT_FOUND`, `SIP_BUSY`, `WRONG_PHONE`, `API_DOWN` |
| `call_bot/config.py` | Renamed `trainee_sip_line` → `sip_line`. Added `error_topic_id: int \| None = None` |
| `call_bot/models/manager.py` | Removed `sip_line: str \| None = None` field |
| `call_bot/services/dev_load.py` | Removed `sip_line` from `ManagerSeed` dataclass and `seed_managers()` |
| `call_bot/services/webhook_result_store.py` | Added `@stamina.retry(on=(ConnectionError, TimeoutError), attempts=3, timeout=5)` on `store_result()` and `consume_results()` |
| `call_bot/repositories/contact_repo.py` | Added `_RETRY = stamina.retry(on=(httpx.ConnectError, httpx.TimeoutException), attempts=3, timeout=10)` on all 8 methods |
| `call_bot/repositories/manager_repo.py` | Same `_RETRY` decorator on all 8 methods |
| `call_bot/middleware/error_handler.py` | **Major rewrite.** Added `_format_error_message()` (traceback + user_id), `_notify_error_topic()` (sends to `owner_group_id`/`error_topic_id`). `except Exception` catch: logs, notifies error topic, returns None (swallows for user) |
| `call_bot/features/trainee/dialog/windows/contact_card.py` | `on_call_impl()` returns `CallError \| None` (was `str \| None`). `on_call()` takes `settings: FromDishka[Settings]`, uses `settings.sip_line`. Error path: writes `call_error` to batch entry, `WRONG_PHONE` sets `unitalk_state`. `contact_card_getter_impl()` new ERROR state: reads `call_error` → renders error text + conditional call button |
| `call_bot/features/trainee/templates.py` | Added 4 error templates: `call_error_no_sip()`, `call_error_sip_busy()`, `call_error_wrong_phone()`, `call_error_generic()`. Added `call_error_text()` + `_CALL_ERROR_MAP` dict dispatch |
| `call_bot/features/trainee/types.py` | Added `call_error: NotRequired[str]` to `BatchEntry` |
| `call_bot/features/trainee/dialog/windows/onboarding.py` | Removed `dialog_data["sip_line"]` persistence |
| `call_bot/features/trainee/dialog/windows/batch_list.py` | Removed `sip_line` from dialog_data store, FSM restore, and `update_data` |
| `call_bot/features/trainee/handlers/start.py` | Removed `saved_sip_line` from FSM persistence |
| `call_bot/features/topic/templates.py` | Removed `sip_line` param from `manager_list_item()` and `manager_card()` |
| `call_bot/features/topic/handlers/trainee_list.py` | Removed `sip_line=m.sip_line` from template calls |
| `main.py` | Removed `sip_line` from ManagerSeed construction |
### How It Works
**A. Retry (`@stamina.retry`):**
- Redis: `store_result()` and `consume_results()` retry 3x on `ConnectionError`/`TimeoutError` (5s timeout)
- Supabase: all repo methods retry 3x on `httpx.ConnectError`/`httpx.TimeoutException` (10s timeout)
- Module-level `_RETRY` constant in each repo avoids line-length issues
**B. SIP error UX (card-based, not popup):**
1. `on_call_impl()` catches SIP errors → returns `CallError` enum
2. `on_call()` writes `call_error` value to batch entry → `switch_to(contact_card)` forces getter re-run
3. Getter reads `call_error` → returns `has_result=True` + `result_text` from `_CALL_ERROR_MAP`
4. `wrong_phone` → also sets `unitalk_state="WRONG_PHONE"` (processed in list as 📵), hides call button
5. Other errors → call button stays (user can retry)
**C. Error topic notification:**
1. `TelegramErrorMiddleware` catches any unhandled `Exception` (after Telegram-specific handlers)
2. Formats traceback (last 5 frames, max 4000 chars) + user_id
3. Sends to `Settings.owner_group_id` / `Settings.error_topic_id` via `bot.send_message()`
4. Notification failure suppressed via `contextlib.suppress(Exception)`
5. Original exception swallowed — user sees no crash
**D. Drop per-manager sip_line:**
- `Settings.sip_line` (env var) replaces per-manager field
- DB migration drops column from `public.managers`
- All dialog/FSM persistence of sip_line removed
### Test Results
- **675 tests pass** (4 new error state tests, 2 retry tests, 8 error notification tests)
- Ruff clean, mypy clean (no new errors), bandit clean, vulture clean
- Radon average A (2.18), no complexity issues
- Commit: 83b7563
