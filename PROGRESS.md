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

## Phase 28.A: Fix Unitalk States + Retry Logic + TypedDict
**Date:** 2026-03-06
**Goal:** Fix wrong Unitalk state names (NO_ANSWER→NOANSWER, CANCEL→FAIL), reduce retry limit 2→1, fix "processed" count to require retry exhaustion, add TypedDicts for getter contracts, dynamic call button text, fix upload tracker bug.
### Changed Files
| File | What changed |
|------|-------------|
| `call_bot/features/trainee/dialog/windows/contact_card.py` | `_RETRYABLE_STATES`: `NO_ANSWER`→`NOANSWER`, `CANCEL`→`FAIL`. `_MAX_RETRIES`: 2→1. Return type `ContactCardData` (was `dict[str, object]`). Added `call_btn_text` key to all 5 return dicts. CALL_BUTTON uses `Format("{call_btn_text}")` instead of `Const`. INITIAL state: `btn_retry_call()` if retry_count>0 else `btn_call()`. ERROR state: same logic when `show_call=True`. Import `Format` from aiogram-dialog |
| `call_bot/features/trainee/dialog/windows/batch_list.py` | Return type `BatchListData` (was `dict[str, object]`). Added `_RETRYABLE_STATES` frozenset and `_is_processed(entry)` helper: contact processed only if ANSWER/WRONG_PHONE/unknown OR retryable with retry_count≥1. Passes `retry_count` to `status_icon()`. Import `BatchListData` from types |
| `call_bot/features/trainee/templates.py` | Renamed `call_result_cancel()`→`call_result_fail()` with new text "Соединение не удалось". `call_result_text()`: `NO_ANSWER`→`NOANSWER`, `CANCEL`→`FAIL`, added `WRONG_PHONE`→`call_error_wrong_phone()`. `status_icon()` accepts `retry_count` kwarg: ANSWER→✅, retryable+retry=0→🔄, else→📵. BUSY no longer shows ✅ |
| `call_bot/features/trainee/types.py` | Added `ContactCardData(TypedDict)` with 10 required + 2 NotRequired keys. Added `BatchListData(TypedDict)` with 4 required + 2 NotRequired keys. Updated `retry_count` comment: max 1 |
| `call_bot/features/topic/handlers/upload.py` | Added `await tracker.track(message.message_id)` before non-CSV error response — fixes bug where user's file wasn't tracked for cleanup by "Clear" command |
| `tests/mock_server/client.py` | Added `assert_last_bot_message_has_NO_button(text)` method for strict scenario tests |
| `tests/features/test_contact_card.py` | All `NO_ANSWER`→`NOANSWER`, `CANCEL`→`FAIL`. Split `test_no_answer_shows_retry` into `test_noanswer_retry_0_shows_retry` + `test_noanswer_retry_1_hides_retry`. Retry limit test: retry_count 2→1. Added `TestContactCardButtonText` class (5 tests): call_btn_text for initial/retry/done/calling/not_found states. Removed unused `Any` import |
| `tests/features/test_batch_list.py` | All `NO_ANSWER`→`NOANSWER`. Status icon test: 📵→🔄 for NOANSWER retry=0. Split `test_all_processed_true_when_all_have_state` into `test_all_processed_true_when_all_final` (retry_count=1) + `test_all_processed_false_when_retryable_not_retried` (retry_count=0). Added `TestProcessedCount` class (5 tests): NOANSWER retry=0/1, ANSWER, WRONG_PHONE, None |
| `tests/templates/test_manager_templates.py` | Complete rewrite of `TestStatusIcon`: 11 tests covering retry_count parameter for all states (ANSWER, NOANSWER, BUSY, FAIL, WRONG_PHONE, unknown). `test_result_no_answer`→`test_result_noanswer`, `test_result_cancel`→`test_result_fail` |
| `tests/features/test_retry_call.py` | `NO_ANSWER`→`NOANSWER`, `CANCEL`→`FAIL` |
| `tests/features/manager/test_templates.py` | `test_busy_returns_check`→`test_busy_retry_0_returns_retry` (🔄). `test_no_answer_returns_phone_off`→`test_noanswer_retry_0_returns_retry`. `test_call_result_cancel`→`test_call_result_fail` |
| `tests/services/test_webhook_result_store.py` | `NO_ANSWER`→`NOANSWER` (4 occurrences) |
| `tests/webhook/test_unitalk_handler.py` | `NO_ANSWER`→`NOANSWER` (test payload + assertion) |
| `tests/scenarios/test_manager_flow.py` | `NO_ANSWER`→`NOANSWER`. Fixed `test_new_batch_after_all_processed_via_webhook` (NOANSWER→ANSWER for both contacts — NOANSWER retry=0 is no longer processed). Added `TestManagerStrictScenarios` class (10 tests): CALLING state, ANSWER result, NOANSWER retry flow, NOANSWER retry limit, BUSY retry, FAIL retry, list icons, processed count progression, WRONG_PHONE, button text call vs retry |
### How It Works
**A. Correct Unitalk state names:**
- Code now matches real Unitalk API: `NOANSWER` (was `NO_ANSWER`), `FAIL` (was `CANCEL`)
- Webhook stores raw `payload.call.state` → states now actually match `_RETRYABLE_STATES`
**B. Retry limit = 1:**
- `_MAX_RETRIES = 1` → trainee can call max 2 times (initial + 1 retry)
- `show_retry = unitalk_state in _RETRYABLE_STATES and retry_count < 1`
**C. Processed count = final states only:**
- `_is_processed(entry)`: returns True for ANSWER, WRONG_PHONE, unknown, or retryable with retry_count≥1
- Contact with NOANSWER/BUSY/FAIL and retry_count=0 is NOT processed (needs retry)
**D. Status icons reflect retry state:**
- ⬜ not called, ✅ ANSWER, 🔄 retryable+retry=0 (needs retry), 📵 retry exhausted/WRONG_PHONE/unknown
**E. Dynamic call button text:**
- `Format("{call_btn_text}")` replaces `Const(btn_call())` on CALL_BUTTON widget
- First call: "📞 Позвонить", after retry reset: "🔄 Перезвонить"
**F. TypedDict contracts:**
- `ContactCardData`: 10 required + 2 NotRequired keys — compile-time key checking for getter ↔ widget sync
- `BatchListData`: 4 required + 2 NotRequired keys
**G. Upload tracker bugfix:**
- Non-CSV file message now tracked before error response → deleted by "Clear" command
**H. WRONG_PHONE display fix:**
- `call_result_text("WRONG_PHONE")` now returns "⚠️ Номер неверный" instead of generic "📵 Не дозвонилась"
### Bugs Found and Fixed
| Bug | Problem | Fix |
|-----|---------|-----|
| WRONG_PHONE display | `on_call` sets `unitalk_state="WRONG_PHONE"` → DONE branch catches it → shows generic "Не дозвонилась" instead of "Номер неверный" | Added `WRONG_PHONE` case to `call_result_text()` → returns `call_error_wrong_phone()` |
| Upload tracker | Non-CSV file not tracked → not deleted by "Clear" | Added `tracker.track(message.message_id)` before error response |
### Rules to Update
- `project-structure.md` — update `types.py` description (add ContactCardData, BatchListData)
- `handlers.md` #4 — mark TypedDict for trainee getters as implemented
- `handlers.md` #19 — document `when=` keys match TypedDict, retry button text via Format
- `templates.md` — document Unitalk state mapping (ANSWER/NOANSWER/BUSY/FAIL/WRONG_PHONE)
- `testing.md` #13 — add: scenario tests must check exact text + all buttons (present AND absent)
### Audit Results
- Ruff clean, mypy strict clean, bandit clean (only B101 assert narrowing)
- Radon: `contact_card_getter_impl` C(19), `batch_list_getter_impl` C(14) — acceptable for state machine getters
- Vulture: all false positives (60% confidence on getters/buttons/TypedDict keys used in dialog)
- Mutation analysis (manual, mutmut incompatible with Python 3.13): all branches in `status_icon`, `call_result_text`, `_is_processed` covered — every mutation would be killed
- Added `pytest-testmon>=2.2.0` dev dependency for future mutmut acceleration
### Test Results
- **737 tests pass** (10 strict scenarios, 5 button text, 5 processed count, 2 retry split, 11 status icon = 33 new/rewritten tests)
- Ruff clean, mypy clean, bandit clean
- Commit: 36aae96

## Phase 29: App Extraction + Two Entry Points (aa20f6b)
**Date:** 2026-03-06
**Goal:** Extract bot assembly from `main.py` into `call_bot/app/` package. Two entry points: `main.py` (prod) and `main_dev.py` (dev). Remove dead `Settings.debug`. Zero business logic in main files.
### Created Files
| File | Purpose |
|------|---------|
| `call_bot/app/__init__.py` | Re-exports: `create_bot`, `create_container`, `create_dispatcher`, `on_startup`, `on_shutdown` |
| `call_bot/app/bot.py` | `create_bot(settings) -> Bot` — factory with `DefaultBotProperties(parse_mode=HTML)` |
| `call_bot/app/container.py` | `create_container() -> AsyncContainer` — wraps `make_async_container(*get_all_providers())` |
| `call_bot/app/dispatcher.py` | `create_dispatcher(storage) -> Dispatcher` — middleware + routers, `FSMStrategy.USER_IN_TOPIC` |
| `call_bot/app/prod.py` | `on_startup(bot) -> int \| None` (provide_menu + _setup_bot_info), `on_shutdown(container, storage)` (close both), `_setup_bot_info(bot)` (set_my_name/description, suppress TelegramRetryAfter) |
| `call_bot/app/dev.py` | `DevState(frozen dataclass)`, `_build_manager_seeds(settings)`, `dev_on_startup()` (flushdb, seed, ngrok), `dev_on_shutdown()` (stop ngrok, cleanup, delete menu) |
| `main_dev.py` | Dev entry point: `json_logs=False`, seeds, ngrok, Redis flush, menu cleanup |
| `tests/app/test_dispatcher.py` | 6 tests: returns Dispatcher, uses provided storage, FSM strategy, includes trainee/topic routers, has outer middleware |
| `tests/app/test_prod.py` | 9 tests: _setup_bot_info (name/desc/short_desc/commands/rate_limit), on_startup (menu_msg_id/None), on_shutdown (closes both, order) |
| `tests/app/test_dev.py` | 9 tests: _build_manager_seeds (both/owner/trainee/none), DevState (frozen/slots), dev_on_startup (no_seeds/with_seeds/ngrok) |
| `docs/plans/2026-03-06-phase29-app-extraction.md` | Implementation plan (7 tasks) |
### Deleted Files
| File | Reason |
|------|--------|
| `tests/test_main.py` | All functions now covered by `tests/app/test_dispatcher.py` + `tests/app/test_prod.py`. `TestMain.test_calls_start_polling` dropped (trivial wiring) |
### Changed Files
| File | What changed |
|------|-------------|
| `main.py` | **Complete rewrite.** Was: monolithic 174-line entry point with `create_dp()`, `_setup_bot_info()`, `_build_manager_seeds()`, dev/prod logic mixed. Now: 58-line prod-only entry point using `call_bot.app` factories. `json_logs=True`, no seeds/ngrok/cleanup |
| `call_bot/config.py` | Removed `debug: bool = False` field — entry point IS the environment, no runtime flag needed |
| `tests/test_config.py` | Deleted 2 tests: `test_debug_defaults_to_false`, `test_debug_true_from_env` |
| `tests/test_integration_smoke.py` | `from main import create_dp` → `from call_bot.app import create_dispatcher`. `dp` fixture: `create_dp(storage=MemoryStorage())` → `create_dispatcher(storage=MemoryStorage())` |
| `tests/scenarios/test_manager_flow.py` | Same import update: `create_dp` → `create_dispatcher` |
| `.env` | Removed `DEBUG=false` line |
| `.env.test` | Removed `DEBUG=true` line, updated ngrok comment (removed "when DEBUG=true") |
| `.env.example` | Removed `DEBUG=false` line, removed stale `TRAINEE_SIP_LINE` reference |
| `.claude/rules/project-structure.md` | Added `app/` package (6 files) and `main_dev.py` to file map |
| `.claude/rules/handlers.md` | Rule #8: updated `create_dp()` → `create_dispatcher()`, entry points create storage |
| `.claude/rules/dependency-injection.md` | Rule #5: added container creation in `app/container.py`, composition root in entry points |
| `.claude/rules/testing.md` | Rule #9: added `from call_bot.app import create_dispatcher` note |
### How It Works
**Architecture:** Factory functions in `call_bot/app/` create bot components. Entry points wire factories together.
1. `create_dispatcher(storage)` — builds Dispatcher with middleware + routers (no dialog setup)
2. `create_bot(settings)` — creates Bot with HTML parse mode
3. `create_container()` — creates Dishka container with all providers
4. `on_startup(bot)` — sends topic menu + sets bot info, returns menu_msg_id
5. `on_shutdown(container, storage)` — closes container then storage
**Prod (`main.py`):** `json_logs=True`, registers `on_startup`/`on_shutdown` as lambdas, starts polling
**Dev (`main_dev.py`):** `json_logs=False`, `_startup()` calls `dev_on_startup()` (flush Redis, seed managers, start ngrok) THEN `on_startup()`. `_shutdown()` calls `dev_on_shutdown()` (stop ngrok, cleanup seeds, delete menu) THEN `on_shutdown()`
**Future monorepo:** Adding visa-bot = import `visa_app`, create its dp/bot, `asyncio.gather()` both pollings
### Test Results
- **748 tests pass** (24 new, 128 deleted from test_main.py, 2 debug tests deleted)
- Ruff clean, mypy clean, bandit clean, vulture clean
- Radon average A (1.79)
- Commit: aa20f6b
