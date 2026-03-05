# Progress
*(Phases 1–21 archived — see git history for details)*

## Phase 22: Manager Management — Topic UI (dc94c7d)
**Date:** 2026-03-03
**Goal:** Add manager list/card/activate/deactivate UI to topic chat. Paginated list, detail cards, FSM cleanup on deactivation. Feature renamed from `manager/` to `trainee/`.
### Created Files
| File | Purpose |
|------|---------|
| `call_bot/features/topic/handlers/managers.py` | `ManagerActionCallback(prefix="mgr")` with `action` (list/detail/activate/deactivate/back), `manager_id`, `page`. Pure functions `build_list_text/keyboard`, `build_card_text/keyboard`. Handlers: list/card/activate/deactivate/back. FSM cleanup on deactivation via `BaseStorage` |
| `call_bot/providers/storage.py` | `StorageProvider(Provider)` — APP scope: provides `BaseStorage` for FSM cleanup |
| `docs/plans/2026-03-03-phase22-manager-management.md` | Implementation plan |
### Changed Files
| File | What changed |
|------|-------------|
| `call_bot/features/manager/` → `call_bot/features/trainee/` | Feature directory renamed. All imports updated across 25+ files |
| `call_bot/features/topic/menu.py` | Added "👥 Менеджеры" button to `MENU_ITEMS` |
| `call_bot/features/topic/templates.py` | Added `format_name()`, manager list/card/button templates |
| `call_bot/repositories/manager_repo.py` | Added `get_all()`, `get_by_id()`, `update_active()` methods |
| `call_bot/models/enums.py` | `ManagerRole` enum updated |
| `main.py` | `RedisStorage` key builder: `DefaultKeyBuilder(with_destiny=True)` for aiogram-dialog compatibility |
### How It Works
1. Owner clicks "👥 Менеджеры" in topic menu → `on_managers_list()` fetches all managers, builds paginated list
2. Click manager → `on_manager_detail()` shows card with name, SIP, active status, activate/deactivate button
3. Deactivate → `update_active(id, False)` + clear manager's FSM state via `BaseStorage` (prevents stale dialog)
4. Two tracked messages: list (edited on pagination) + card (sent/edited on detail, deleted on back/toggle)
### Test Results
- **600+ tests pass** (including handler integration tests)

## Phase 23: Protocols + TypedDict — Type-Safe Boundaries (dc94c7d)
**Date:** 2026-03-03
**Goal:** Split monolithic protocols into ISP-compliant repository/service protocols. Add MessageTracker protocols with FSMMessageTracker implementation. Create BatchEntry TypedDict for type-safe FSM data.
### Created Files
| File | Purpose |
|------|---------|
| `call_bot/repositories/protocols.py` | 8 ISP repository protocols: `ContactBatchReader`, `ContactPhoneChecker`, `ContactByIdReader`, `ContactBulkWriter`, `ManagerAuthChecker`, `ManagerRoleReader`, `ManagerListReader`, `ManagerActiveWriter`. Each `@runtime_checkable`, named `<Entity><Action>` |
| `call_bot/features/trainee/types.py` | `BatchEntry(TypedDict)` with `contact_id: int`, `call_state: str \| None`, `seconds_talk: NotRequired[int]` |
| `tests/features/topic/services/test_message_tracker.py` | Tests for `FSMMessageTracker` named methods |
| `docs/plans/2026-03-03-phase23-message-tracker-protocols.md` | Implementation plan (7 tasks) |
### Changed Files
| File | What changed |
|------|-------------|
| `call_bot/services/protocols.py` | Rewritten: 5 service protocols: `CallInitiator`, `BatchFetcher`, `CsvImporter`, `WebhookResultWriter`, `WebhookResultConsumer` |
| `call_bot/features/topic/services/message_tracker.py` | Renamed `MessageTracker` → `FSMMessageTracker`. Added `track_named()`, `get_named()`, `delete_named()` methods |
| `call_bot/features/topic/handlers/managers.py` | Replaced constants with named tracker |
| Providers (`batch.py`, `import_.py`, `webhook.py`, `contact.py`, `manager.py`) | `AnyOf` expanded for ISP protocols |
| 13+ test files | Updated imports, DI wiring, `BatchEntry` type annotations |
### Test Results
- **617 tests pass** (6 new, 0 failures). Commit: dc94c7d

## Phase 24: Topic Bugfixes + Cleanup + Renames (fcfecb6)
**Date:** 2026-03-04
**Goal:** Fix error handling bugs, rename handler files to match domain terminology, refactor `DevBootstrapService` → `DevLoadService` with protocol-based DI, fix role enum in batch filter.
### Created Files
| File | Purpose |
|------|---------|
| `call_bot/services/dev_load.py` | `DevLoadService` — protocol-based replacement. `seed_managers()` + `cleanup()` |
| `call_bot/providers/dev_load.py` | `DevLoadProvider(Provider)` — APP scope |
| `tests/services/test_dev_load.py` | 11 unit tests |
### Changed Files
| File | What changed |
|------|-------------|
| `call_bot/features/topic/handlers/upload.py` | `try/except ImportValidationError` inline where tracker available. `state.clear()` → `state.set_state(None)` |
| `add_manager.py` → `add_trainee.py`, `managers.py` → `trainee_list.py` | File renames |
| `call_bot/repositories/protocols.py` | Added `ContactBulkDeleter`, `ManagerBulkWriter`, `ManagerBulkDeleter` |
| `call_bot/features/trainee/dialog/windows/batch_list.py` | `ManagerRole.MANAGER` → `ManagerRole.TRAINEE` |
### Bugs Found and Fixed
- **Mutable list reference in `cleanup()`** — `list(self._seeded_tg_ids)` defensive copy
- **Wrong role filter in batch_list** — `ManagerRole.TRAINEE`
### Test Results
- **596 tests pass**. Commit: fcfecb6

## Performance Audit + Config Cleanup (dd2d13c)
**Date:** 2026-03-04
**Goal:** `/perf` audit of 70+ files. 4 fixes: `bot.get_me()` → `bot.me()`, TTLCache in TopicAccessMW, `build_list_page()` single-pass, parallel FSM clear via `asyncio.gather()`. Config: `owner_group_id`/`owner_thread_id` optional.
### Test Results
- **20 tests pass** (10 build_list_page + 3 card + 7 topic_access). Commits: 50a2393, dd2d13c

## Design Patterns Audit — 14 Fixes (e678101)
**Date:** 2026-03-04
**Goal:** `/patterns` audit: 20 findings, 14 fixed. Tighter types (`Any` → `Bot`, concrete → Protocol), DI improvements, DRY extraction (`_deny`, `_empty_batch`, `_record_result`, `_edit_or_send`), Redis pipeline, dict-based validators.
### Test Results
- **108 tests pass**. Net: −78 lines. Commit: e678101

## Python Idioms Audit — 6 Fixes (76bcb1b)
**Date:** 2026-03-04
**Goal:** `/idioms` audit of 60+ files. 6 fixes: 3 walrus `:=` (import_service.py), 2 comprehensions (trainee_list.py), 1 `attrgetter` (batch_list.py).
### Test Results
- No behavioral changes. Commit: 76bcb1b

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
