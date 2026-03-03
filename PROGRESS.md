# Progress
*(Phases 1–12 archived — see git history for details)*

## Phase 13: Topic Module
**Date:** 2026-02-28
**Goal:** Add `features/topic/` — owner forum topic menu with CSV upload, clear contacts, add manager. Includes TopicAccessMiddleware (owner-only access), MessageTracker (FSM-based message tracking for batch deletion), inline menu with callbacks, FSM handlers, and `provide_menu` startup hook.
### Created Files

| File | Purpose |
|------|---------|
| `call_bot/features/topic/__init__.py` | `setup() -> Router` — creates router with `TopicAccessMiddleware` on message + callback_query outer middleware, registers handlers |
| `call_bot/features/topic/templates.py` | `TopicTemplates(frozen dataclass)` — 16 Russian-only `@staticmethod` methods: menu_header, request_csv_file, import_result, import_error, invalid_file, processing, cleared, no_access, enter_manager_id, manager_not_found, manager_link, invalid_manager_id, btn_upload, btn_clear, btn_add_manager |
| `call_bot/features/topic/callbacks.py` | `TopicMenuCallback(CallbackData, prefix="topic_menu")` with `action: str` field |
| `call_bot/features/topic/menu.py` | `MenuItem(frozen dataclass)`, `MENU_ITEMS` list (upload, add_manager, clear), `build_menu_keyboard() -> InlineKeyboardMarkup` |
| `call_bot/features/topic/services/message_tracker.py` | `MessageTracker` — FSM-based message ID tracking. `track(message_id)` adds to FSM data, `send_and_track(bot, chat_id, text)` sends + tracks, `clear_all(bot, chat_id)` bulk deletes tracked messages |
| `call_bot/features/topic/middleware/topic_access.py` | `TopicAccessMiddleware(BaseMiddleware)` — restricts to owner in configured topic. `schedule_delete()` for fire-and-forget message cleanup with `_pending` task set |
| `call_bot/features/topic/handlers.py` | `register_handlers(router)` — local `_TopicSG` (waiting_csv, waiting_manager_id). Handlers: on_upload (ask CSV), on_csv_received (download + import), on_non_csv_in_upload (remind), on_clear (batch delete), on_add_manager (ask ID), on_manager_id_entered (validate + DB lookup). Error handler catches `ImportValidationError` |
| `call_bot/features/topic/provide_menu.py` | `provide_menu(bot)` — sends inline menu to owner topic at startup |
| `tests/features/topic/test_templates.py` | 16 tests for all TopicTemplates methods |
| `tests/features/topic/test_menu.py` | 6 tests: callback roundtrip, keyboard builder, button labels |
| `tests/features/topic/test_message_tracker.py` | 7 tests: track, send_and_track, clear_all (success, empty, error) |
| `tests/features/topic/test_topic_access.py` | 5 tests: wrong chat/thread skip, owner allowed, non-owner message/callback blocked |
| `tests/features/topic/test_provide_menu.py` | 2 tests: sends message, has inline keyboard |
| `tests/features/topic/test_handlers.py` | 8 integration tests via MockTelegramBot + Dishka DI: upload flow (ask CSV, success, validation error), clear flow, add manager flow (ask ID, not found, invalid format, found) |
| `tests/features/topic/test_templates_hypothesis.py` | 3 property-based tests: import_result never crashes, import_error contains text, manager_link contains username |
### Changed Files

| File | What changed |
|------|-------------|
| `main.py` | Added `FSMStrategy.USER_IN_TOPIC` to Dispatcher (FSM key = chat_id + user_id + thread_id). Added `_on_startup()` hook calling `provide_menu(bot)` |
| `tests/features/test_discovery.py` | Updated: 3→4 routers, added `"topic"` assertion |
| `tests/strategies.py` | Added topic strategies: `import_totals`, `import_imported`, `import_skipped`, `bot_usernames` |
| `tests/test_main.py` | Added `mock_dp.startup` mock for provide_menu startup hook |
### How It Works
1. `setup()` creates Router with `TopicAccessMiddleware` on outer middleware — intercepts all messages/callbacks in the topic
2. Middleware checks: correct chat_id + thread_id from settings → resolves `ManagerReader` from Dishka → checks `role == OWNER and is_active`
3. Non-owners: CallbackQuery gets popup alert, Message gets reply + auto-delete via `schedule_delete()`
4. Owner clicks menu button → `TopicMenuCallback` dispatches to handler → FSM state set → owner sends data → handler processes
5. `MessageTracker` stores message IDs in FSM data for batch deletion via "Clear" button
6. `provide_menu(bot)` sends inline keyboard at startup via `dp.startup.register()`
7. `FSMStrategy.USER_IN_TOPIC` isolates FSM state per (chat_id, user_id, thread_id) — prevents cross-topic interference
### Key Design Decisions
- **Middleware on router, not global** — `TopicAccessMiddleware` only applies to topic feature router, not all updates
- **`schedule_delete` with `_pending` set** — fire-and-forget safe: tasks held in module-level set via `add_done_callback(discard)`, prevents GC of running tasks
- **`isinstance(msg, Message)` guard** — CallbackQuery.message can be `InaccessibleMessage` which lacks `chat`/`message_thread_id`. Guard returns None early
- **`CONTAINER_NAME` from dishka** — uses `dishka.integrations.aiogram.CONTAINER_NAME` constant, not hardcoded string
- **Russian-only templates** — topic is owner-only feature, no `_t()` needed
### Test Results
- **466 tests pass** (47 new topic tests)
- Audit: complexity A (2.09 avg), `TopicAccessMiddleware.__call__` C(15) acceptable for middleware. 0 dead code, 0 security
- Hypothesis: 3 property tests (import_result, import_error, manager_link)
- Mutmut: blocked by environment issue (flatpak symlink)

## Phase 13.5: Topic Refactoring — Sub-Routers per Flow
**Date:** 2026-02-28
**Goal:** Split monolith `handlers.py` into `handlers/` package with separate Router per flow. Each flow creates a fresh router via factory function to avoid aiogram's singleton re-attach issue.
### Created Files

| File | Purpose |
|------|---------|
| `call_bot/features/topic/handlers/__init__.py` | `register_all(router)` — includes all sub-routers via `create_*_router()` factories, registers error handler on parent |
| `call_bot/features/topic/handlers/upload.py` | `create_router() -> Router("topic_upload")` — on_upload, on_csv_received, on_non_csv_in_upload |
| `call_bot/features/topic/handlers/clear.py` | `create_router() -> Router("topic_clear")` — on_clear |
| `call_bot/features/topic/handlers/add_manager.py` | `create_router() -> Router("topic_add_manager")` — on_add_manager, on_manager_id_entered |
| `call_bot/features/topic/errors.py` | `topic_error_handler` — catches `ImportValidationError`, registered on parent router |
| `call_bot/features/topic/states.py` | `TopicSG(StatesGroup)` — `waiting_csv`, `waiting_manager_id` (extracted from old `_TopicSG`) |
### Deleted Files

| File | Reason |
|------|--------|
| `call_bot/features/topic/handlers.py` | Monolith replaced by `handlers/` package |
### Changed Files

| File | What changed |
|------|-------------|
| `call_bot/features/topic/__init__.py` | `register_handlers(router)` → `register_all(router)` import |
### How It Works
1. `setup()` creates parent Router with `TopicAccessMiddleware`
2. `register_all(router)` calls `create_upload_router()`, `create_clear_router()`, `create_add_manager_router()` — each returns fresh Router instance
3. Sub-routers included into parent via `router.include_router()` — inherit parent's middleware
4. Error handler registered on parent router — catches errors from all sub-routers
5. Factory pattern (`create_router()`) instead of module-level singletons — allows multiple `setup()` calls in tests without "Router is already attached" error
### Key Design Decision
- **Factory functions, not module-level routers** — aiogram Router can only be attached to one parent. Module-level `upload_router = Router()` breaks when `setup()` called multiple times (e.g. in test fixtures). `create_router()` returns fresh instance each time
### Test Results
- **466 tests pass** (no changes to tests — imports via `setup_topic` unchanged)
- Audit: complexity A (1.4 avg). 0 dead code, 0 security

## Phase 14: Manager Feature — Unified Module
**Date:** 2026-02-28
**Goal:** Merge `features/manager_start/` and `features/manager_dialog/` into unified `features/manager/` module. Add ManagerAccessMiddleware (DB-driven access control with TTLCache) on parent router, ContentFilterMiddleware (blocks junk messages) on dialog sub-router. Extract `schedule_delete()` to `common/` for reuse.
### Created Files

| File | Purpose |
|------|---------|
| `call_bot/common/schedule_delete.py` | Shared `schedule_delete(bot, chat_id, message_ids, delay)` + `_delete_after()` — fire-and-forget safe with `_pending` task set. Used by TopicAccessMiddleware and ContentFilterMiddleware |
| `call_bot/features/manager/__init__.py` | `setup() -> Router` — wires ManagerAccessMiddleware (message + callback_query), registers start_router BEFORE dialog, attaches ContentFilterMiddleware to dialog sub-router |
| `call_bot/features/manager/states.py` | `ManagerSG(StatesGroup)` — batch_list, contact_card, call_result states (moved from `states/manager.py`) |
| `call_bot/features/manager/templates.py` | `ManagerTemplates(frozen dataclass)` — 15 `@staticmethod` methods: access (`no_access`, `deactivated`), filter (`text_only`), start (`instruction`), dialog (`batch_header`, `batch_empty`, `contact_card`, `call_result_saved`, `result_header`), buttons (`btn_call`, `btn_result`, `btn_back`, `btn_reached`, `btn_not_reached`). Bilingual via `_t()` |
| `call_bot/features/manager/middleware/access.py` | `ManagerAccessMiddleware(BaseMiddleware)` — resolves `ManagerReader` from Dishka, checks DB. Unknown/deactivated user → reply once (TTLCache 24h, maxsize=10_000), then silent. Active → `data["manager"] = manager` |
| `call_bot/features/manager/middleware/content_filter.py` | `ContentFilterMiddleware(BaseMiddleware)` — blocks ALL messages reaching dialog sub-router. Reply + `schedule_delete()` both messages after 3s |
| `call_bot/features/manager/handlers/__init__.py` | `register_all(router)` — includes `create_start_router()` into parent |
| `call_bot/features/manager/handlers/start.py` | `create_start_router() -> Router("manager_start_handler")` — `/start` launches `dialog_manager.start(ManagerSG.batch_list, mode=RESET_STACK)`. Factory pattern for re-entrant `setup()` |
| `call_bot/features/manager/dialog/__init__.py` | `create_dialog() -> Dialog("manager_dialog")` — 3 Windows: batch_list, contact_card, call_result |
| `tests/common/test_schedule_delete.py` | 3 tests: happy path, empty list no-op, delete failure logged |
| `tests/features/manager/test_templates.py` | 20 tests: all 15 template methods + contact_card variations |
| `tests/features/manager/test_access_middleware.py` | 5 tests: active manager passes, unknown blocked, deactivated blocked, TTLCache one-reply, non-message pass-through |
| `tests/features/manager/test_content_filter.py` | 8 tests: message blocked + schedule_delete called, callback passes, bot/message_id/chat_id correctness, reply text |
| `tests/features/manager/test_templates_hypothesis.py` | 2 property tests: contact_card never crashes with random inputs, instruction returns non-empty |
### Moved Files

| File | From → To |
|------|-----------|
| `call_bot/features/manager/dialog/windows/batch_list.py` | `features/manager_dialog/windows/batch_list.py` → updated imports |
| `call_bot/features/manager/dialog/windows/contact_card.py` | `features/manager_dialog/windows/contact_card.py` → updated imports |
| `call_bot/features/manager/dialog/windows/call_result.py` | `features/manager_dialog/windows/call_result.py` → updated imports |
### Deleted Files

| File | Reason |
|------|--------|
| `call_bot/features/manager_start/` | Merged into `features/manager/handlers/start.py` |
| `call_bot/features/manager_dialog/` | Merged into `features/manager/dialog/` |
| `call_bot/states/manager.py` | Moved to `features/manager/states.py` |
### Changed Files

| File | What changed |
|------|-------------|
| `call_bot/features/topic/middleware/topic_access.py` | Removed local `_pending`, `_delete_after`, `schedule_delete` — now imports from `common.schedule_delete` |
| `call_bot/features/__init__.py` | `PRIORITY` dict changed from `{"cleanup": 999}` to `{}` |
| `tests/features/test_discovery.py` | Updated: 4→3 routers (manager_start + manager_dialog merged into manager). Added `TestManagerSetup` class |
| `tests/test_main.py` | Updated router name assertions: `"manager_dialog"/"manager_start"` → `"manager"/"topic"` |
| `tests/features/manager/test_start.py` | Added `ManagerReader` to DI mocks — ManagerAccessMiddleware needs it |
| `tests/features/manager/test_manager_flow.py` | Added `_make_test_manager()` factory, ManagerReader mock returning valid manager for test user |
| `tests/features/manager/test_integration_smoke.py` | `OWNER_ID = DEFAULT_USER_ID` — ensures test user passes ManagerAccessMiddleware |
| `tests/features/manager/test_batch_list.py` | Import path updates: `manager_dialog` → `manager` |
| `tests/features/manager/test_call_result.py` | Import path updates: `manager_dialog` → `manager` |
| `tests/features/manager/test_contact_card.py` | Import path updates: `manager_dialog` → `manager` |
| `tests/features/manager/test_manager_dialog.py` | `setup()` → `create_dialog()` for dialog-only tests |
### How It Works
1. `auto_discover()` finds `features/manager/` with `setup()` → includes into Dispatcher
2. `setup()` creates Router "manager", attaches `ManagerAccessMiddleware` on message + callback_query outer middleware
3. `register_all(router)` includes `create_start_router()` — catches `/start` first
4. `create_dialog()` returns Dialog with 3 windows. `ContentFilterMiddleware` attached to dialog's message middleware
5. Flow: User sends message → ManagerAccessMiddleware checks DB → Active: `data["manager"]` set → `/start` → start_router catches → `dialog_manager.start()` → Dialog renders
6. Junk text → ManagerAccessMiddleware ✅ → start_router skips → dialog → ContentFilterMiddleware → reply + schedule_delete both after 3s
7. Button click → ManagerAccessMiddleware passes (not Message) → dialog handles callback_query (ContentFilterMiddleware not on callback_query)
### Key Design Decisions
- **Sub-router order is critical** — start_router MUST be included BEFORE dialog in `register_all()`. Otherwise `/start` reaches dialog → ContentFilterMiddleware blocks it as junk
- **Factory pattern for routers** — `create_start_router()` and `create_dialog()` return fresh instances. Module-level Router singletons cause "Router is already attached" on re-entrant `setup()` (e.g. multiple test fixtures)
- **Two ManagerAccessMiddleware instances** — one for message, one for callback_query. The callback_query instance passes through immediately (`not isinstance(event, Message)`). Its TTLCache is unused but pattern is required by aiogram's per-event-type middleware registration
- **`schedule_delete` in `common/`** — shared by TopicAccessMiddleware and ContentFilterMiddleware. Fire-and-forget safe via `_pending` set
### Bugs Found and Fixed
- **admin_upload accidentally deleted** — `rm -rf` on old dirs removed adjacent feature. Fixed with `git checkout HEAD -- call_bot/features/admin_upload/`
- **"Router is already attached"** — module-level `start_router = Router()` broke re-entrant `setup()`. Converted to factory function
- **ManagerAccessMiddleware blocks test users** — old tests didn't provide ManagerReader mock. Added mock returning valid Manager for default test user_id
### Test Results
- **478 tests pass** (38 new Phase 14 tests, 2 hypothesis property tests)
- Audit: complexity A (2.6 avg). `ManagerAccessMiddleware.__call__` B(7), `ManagerTemplates.contact_card` B(9) — acceptable. 0 dead code, 0 security, 0 type issues
- Hypothesis: 2 property tests (contact_card, instruction)
- Mutmut: blocked by pre-existing environment issue (flatpak symlink)

## Phase 15: Manager Flow Rework — /help + Bot Info
**Date:** 2026-03-01
**Goal:** Add `/help` command with bilingual instruction text, configure bot info at startup (`set_my_name`, `set_my_description`, `set_my_short_description`, `set_my_commands`). Remove unused `instruction()` method.
### Created Files

| File | Purpose |
|------|---------|
| `call_bot/features/manager/handlers/help.py` | `create_help_router() -> Router("manager_help")` — `/help` command handler, calls `ManagerTemplates.help_instruction()` |
| `tests/features/manager/test_help_handler.py` | Integration test via `MockTelegramBot` — verifies `/help` returns text containing `/start` |
### Changed Files

| File | What changed |
|------|-------------|
| `call_bot/templates/bot_description.py` | Added `bot_name() -> "Call Bot"`, `short_description()` (bilingual), `cmd_help()` (bilingual). Updated `bot_description()` with longer bilingual text |
| `call_bot/features/manager/templates.py` | Added `help_instruction()` — 7-step bilingual usage guide. Deleted unused `instruction()` method |
| `call_bot/features/manager/handlers/__init__.py` | `register_all()` now includes `create_help_router()` after `create_start_router()`. Order: start → help → dialog |
| `main.py` | Added `_setup_bot_info(bot)` — calls `set_my_name`, `set_my_description`, `set_my_short_description`, `set_my_commands` (start + help). Called from `_on_startup()` after `provide_menu()` |
| `tests/templates/test_bot_description.py` | Added 5 tests: `test_bot_name`, `test_short_description[ru/uz]`, `test_cmd_help[ru/uz]` |
| `tests/features/manager/test_templates.py` | Added `test_help_instruction[ru/uz]`. Removed `test_instruction[ru/uz]` (dead method deleted) |
| `tests/test_main.py` | Added `TestSetupBotInfo` class — 4 tests: sets name, description, short_description, commands (start + help) |
### How It Works
1. At startup: `_on_startup()` → `_setup_bot_info(bot)` sets bot name, description, short_description, and commands via Telegram API
2. Manager sends `/help` → ManagerAccessMiddleware checks access → help_router catches → `ManagerTemplates.help_instruction()` → 7-step guide sent
3. Bot menu in Telegram shows two commands: `/start` (Начать работу) and `/help` (Инструкция)
### Test Results
- **40 tests pass** in changed files (12 new, 2 deleted)
- 1 pre-existing failure (`test_includes_admin_router` — `admin_upload` feature missing from `chain_tail`, unrelated)
- Audit: complexity A (1.5 avg). 0 dead code, 0 security, 0 type issues

## Phase 16: Integration + Smoke Tests
**Date:** 2026-03-01
**Goal:** Verify the assembled bot works as a whole — all features coexist, access control works, routing doesn't conflict. Delete orphaned test artifacts from removed `admin_upload` and `filters` modules. Update architecture docs.
### Deleted Files

| File | Reason |
|------|--------|
| `tests/features/test_admin_upload.py` | Feature `admin_upload` replaced by `topic` in Phase 13 |
| `tests/features/admin_upload/test_templates.py` | Orphaned — feature no longer exists |
| `tests/features/admin_upload/__init__.py` | Orphaned |
| `tests/filters/test_roles.py` | `filters/` module no longer exists |
| `tests/filters/__init__.py` | Orphaned |
| `call_bot/states/__init__.py` | Orphaned — states moved to `features/manager/states.py` in Phase 14 |
### Changed Files

| File | What changed |
|------|-------------|
| `call_bot/features/manager/__init__.py` | **Bug fix:** Added `router.message.filter(F.chat.type == ChatType.PRIVATE)` — prevents group messages from entering the manager router, which was causing ContentFilterMiddleware to block topic messages before they reached the topic router |
| `tests/features/test_discovery.py` | Removed `admin_upload` references: count 3→2, removed `TestAdminUploadSetup`. Added 3 tests to `TestManagerSetup`: `test_has_private_chat_filter`, `test_has_message_outer_middleware`, `test_has_callback_outer_middleware` |
| `tests/test_main.py` | Removed `test_includes_admin_router` (admin_upload feature no longer exists) |
| `tests/test_integration_smoke.py` | Replaced orphaned `TestAdminFlow` with 5 new test classes: `TestTopicFlow`, `TestAccessControl`, `TestManagerCommands`, `TestCrossFlowCoexistence`. Added `_topic_bot_kwargs()` helper, `OWNER_GROUP_ID`/`OWNER_THREAD_ID` constants, `_make_deactivated_manager()` factory |
| `.claude/rules/architecture.md` | Updated project structure: removed `admin_upload/`, `filters/roles.py`. Added `i18n.py`, `handlers/help.py`. Updated `setup()` description to mention `F.chat.type==PRIVATE` filter |
### Created Files

| File | Purpose |
|------|---------|
| `docs/plans/2026-03-01-phase16-integration-smoke-design.md` | Design doc for Phase 16 |
| `docs/plans/2026-03-01-phase16-integration-smoke.md` | Implementation plan for Phase 16 |
### How It Works
**Smoke tests use `create_dp()` → full wiring with MockTelegramBot + Dishka DI mocks:**
1. `TestManagerFlow` — manager sends `/start` in private chat → dialog opens with contacts
2. `TestTopicFlow` — owner clicks "upload" callback in topic → sends CSV → import result shown
3. `TestAccessControl` (3 tests) — unknown user blocked, deactivated manager blocked, non-owner topic callback gets popup alert
4. `TestManagerCommands` (2 tests) — `/help` returns instruction with `/start` mention, junk message after `/start` blocked by ContentFilterMiddleware
5. `TestCrossFlowCoexistence` — owner uploads CSV via topic, then manager uses private chat — both flows work in same Dispatcher without routing conflicts
### Bugs Found and Fixed
- **Manager router intercepting group messages** — `ManagerAccessMiddleware` had no chat type filter, so group messages from the topic chat entered the manager router. Owner passed access check, message reached dialog's `ContentFilterMiddleware`, which blocked it as junk. Topic messages never reached the topic router. **Fix:** Added `router.message.filter(F.chat.type == ChatType.PRIVATE)` to the manager router's setup — non-private messages skip the manager router entirely and propagate to the topic router
### What Still Doesn't Work
- 6 pre-existing test failures in `test_start.py` and `test_manager_flow.py` — tests expect Russian text but `BOT_LANG=uz` in `.env.test` returns Uzbek. Not introduced by this phase
- 2 pre-existing DB errors in `test_contact_repo.py` — test environment connection issues
### Test Results
- **471 tests pass** (11 new Phase 16 tests: 8 smoke + 3 setup), 6 pre-existing failures, 2 pre-existing DB errors
- Audit: complexity A (1.0). 0 dead code, 0 security, 0 type issues

## Phase 17: Infrastructure — RedisStorage + Config + DB Migration
**Date:** 2026-03-03
**Goal:** Prepare infrastructure for Unitalk integration — persistent FSM storage (Redis), Unitalk config fields, `sip_line` column on managers table. No new services or features — groundwork only.
### Created Files

| File | Purpose |
|------|---------|
| `supabase/migrations/20260302160000_add_sip_line.sql` | `ALTER TABLE public.managers ADD COLUMN IF NOT EXISTS sip_line text` — pushed to both prod and test DBs via `supabase db push` |
| `docs/plans/2026-03-02-phase17-infrastructure.md` | Implementation plan for Phase 17 |
| `docs/call-bot-unitalk-changes.md` | Unitalk integration spec (Phases 17–22) |
### Changed Files

| File | What changed |
|------|-------------|
| `pyproject.toml` | Added `redis>=5.0.0` dependency (installed redis 7.2.1) |
| `call_bot/config.py` | Added 4 fields to `Settings`: `redis_url: str = "redis://localhost:6379/0"`, `unitalk_api_url: str = "https://api.unitalk.cloud/api"`, `unitalk_api_token: str = ""`, `unitalk_webhook_secret: str = ""` |
| `call_bot/models/manager.py` | Added `sip_line: str \| None = None` field to `Manager` model (between `is_active` and `created_at`) |
| `main.py` | `MemoryStorage` → `RedisStorage`. Import `BaseStorage` + `RedisStorage`. `create_dp(storage: BaseStorage \| None = None)` — defaults to `RedisStorage.from_url(get_settings().redis_url)`, accepts any storage for tests |
| `tests/test_config.py` | Added 3 tests: `test_redis_url_defaults`, `test_redis_url_from_env`, `test_unitalk_fields_required` |
| `tests/test_main.py` | Renamed `test_has_memory_storage` → `test_has_redis_storage`, asserts `isinstance(dp.storage, RedisStorage)` |
| `tests/models/test_manager.py` | Added 2 tests: `test_sip_line_defaults_to_none`, `test_sip_line_set` |
| `tests/conftest.py` | Added `sip_line: str \| None = None` param to `create_test_manager()` helper |
| `tests/repositories/test_manager_repo.py` | Added 2 integration tests: `test_returns_sip_line`, `test_sip_line_defaults_to_none` |
| `tests/scenarios/test_manager_flow.py` | Fixed hang: `create_dp()` → `create_dp(storage=MemoryStorage())` — scenario tests don't need Redis |
| `.claude/rules/architecture.md` | Updated `main.py` comment (RedisStorage), `config.py` comment (redis_url, unitalk_* fields) |
| `.claude/rules/handlers.md` | Rule 8 rewritten: FSM storage = Redis, persists across restarts |
### How It Works
1. `create_dp()` creates `RedisStorage.from_url(settings.redis_url)` — FSM state persists across bot restarts
2. Tests pass `MemoryStorage()` via `create_dp(storage=MemoryStorage())` — no Redis needed for unit/integration tests
3. `Settings` loads `redis_url` from env (default `redis://localhost:6379/0`), test uses DB 1 to avoid conflicts
4. `sip_line` on `Manager` model maps to `sip_line text` column in DB — stores Unitalk SIP line identifier per manager (used in Phase 18+)
### Bugs Found and Fixed
- **Scenario tests hanging** — `create_dp()` without args now creates `RedisStorage` which tries to connect to Redis. Tests with no Redis running hang indefinitely. **Fix:** pass `MemoryStorage()` explicitly in test fixtures
- **Mypy `arg-type` error** — `create_dp(storage: RedisStorage | None)` rejects `MemoryStorage`. **Fix:** widened type to `BaseStorage | None`
### Test Results
- **481 tests collected**, 7 new Phase 17 tests (3 config + 2 manager model + 2 repo integration)
- Pre-existing language failures in `test_start.py` / `test_manager_flow.py` fixed by user (swapped `BOT_LANG` in `.env`/`.env.test`)
- Ruff: clean. Mypy: 0 new errors (pre-existing mock_server issues only)
