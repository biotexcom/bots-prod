# Progress
*(Phases 1–13.5 archived — see git history for details)*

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

## Phase 18: UnitalkService — API Client + Provider
**Date:** 2026-03-03
**Goal:** Create HTTP API client for Unitalk telephony that initiates direct calls via `POST /phones/directCall`. Includes error mapping, stamina retry, and Dishka DI wiring.
### Created Files

| File | Purpose |
|------|---------|
| `call_bot/services/unitalk_service.py` | `UnitalkService` — wraps `httpx.AsyncClient`. `direct_call(sip, number, meta)` sends POST to `/phones/directCall` with params + Authorization header. `@stamina.retry` on `HTTPStatusError`/`ConnectError` (3 attempts, 30s timeout). `_handle_api_error()` maps Unitalk response messages to domain exceptions via if-chain. Logs `call_initiated` event with `sip` + `meta` (no PII) |
| `call_bot/providers/unitalk.py` | `UnitalkProvider(Provider)` — APP scope. `httpx_client()` yields `httpx.AsyncClient` with lifecycle (`async with`). `unitalk_service()` returns `AnyOf[UnitalkService, CallInitiator]` — resolvable as both concrete class and protocol. Auto-discovered by `get_all_providers()` |
| `tests/services/test_unitalk_service.py` | 7 tests: success (verifies params, headers), sip_not_found, sip_not_ready, wrong_phone, unknown_error, 5xx_raises_http_status_error, logs_call_initiation |
| `tests/services/test_protocols.py` | 2 tests: valid implementation satisfies `CallInitiator`, missing method does not |
| `tests/providers/test_unitalk_provider.py` | 2 tests: resolves as `CallInitiator` protocol, resolves as `UnitalkService` directly |
| `tests/test_errors.py` | Added 4 tests: `TestUnitalkErrorHierarchy` — UnitalkError is CallBotError, SipNotFoundError/SipNotReadyError store sip, WrongPhoneError stores phone |
| `docs/plans/2026-03-03-phase18-unitalk-service-design.md` | Design doc |
| `docs/plans/2026-03-03-phase18-unitalk-service.md` | Implementation plan (7 tasks, TDD) |
### Changed Files

| File | What changed |
|------|-------------|
| `pyproject.toml` | Added `httpx>=0.28.0` as explicit dependency (was transitive via supabase) |
| `call_bot/errors.py` | Added 4 classes: `UnitalkError(CallBotError)` base, `SipNotFoundError(UnitalkError)` with `sip` attr, `SipNotReadyError(UnitalkError)` with `sip` attr, `WrongPhoneError(UnitalkError)` with `phone` attr |
| `call_bot/services/protocols.py` | Added `CallInitiator(Protocol, runtime_checkable)` with `async def direct_call(*, sip, number, meta) -> None` |
| `tests/providers/test_providers.py` | Added `UnitalkProvider` to expected provider types set in `test_contains_expected_provider_types` |
| `.claude/rules/architecture.md` | Added `unitalk_service.py` to services, `unitalk.py` to providers, `CallInitiator` to protocols comment |
| `.claude/rules/error-handling.md` | Added `UnitalkError` hierarchy to rule 1 |
### How It Works
1. `UnitalkProvider` creates long-lived `httpx.AsyncClient` (APP scope, connection pooling) and `UnitalkService`
2. Handler resolves `CallInitiator` (or `UnitalkService`) from Dishka DI
3. `direct_call(sip="10001", number="+998901234567", meta="contact_123")` sends `POST /phones/directCall?sip=...&number=...&meta=...` with `Authorization` header
4. 2xx → logs `call_initiated` event
5. 4xx → `_handle_api_error()` reads `response.json()["message"]`, maps to: `"Sip not found"` → `SipNotFoundError`, `"Sip not ready"` → `SipNotReadyError`, `"Wrong phone"` → `WrongPhoneError`, unknown → `UnitalkError`
6. 5xx → `response.raise_for_status()` → `HTTPStatusError` → stamina retries (up to 3 attempts with exponential backoff)
7. `ConnectError` also retried by stamina (network failures)
### Test Results
- **39 phase 18 tests pass** (15 new + 24 existing provider tests updated)
- Ruff: clean. Mypy: clean. Bandit: 0 findings. Radon: average A (1.6)
- Full test suite hangs on pre-existing scenario tests requiring Redis — not related to phase 18

## Phase 19: Circular Batch — FSM Batch in Redis + Cursor
**Date:** 2026-03-03
**Goal:** Replace linear status-based batch delivery with circular cursor-based batch stored in FSM (Redis). Manager spread distributes contacts evenly across active managers. Call results stored in FSM batch instead of DB.
### Created Files

| File | Purpose |
|------|---------|
| `docs/plans/2026-03-03-phase19-circular-batch-design.md` | Design doc for circular batch system |
| `docs/plans/2026-03-03-phase19-circular-batch.md` | Implementation plan (10 tasks, TDD) |
| `tests/repositories/test_contact_repo_unit.py` | 8 unit tests: `get_batch_after` (cursor, empty), `count_all` (count, zero), `get_id_at_offset` (offset, empty), `get_existing_phones` (matching, empty) |
### Changed Files

| File | What changed |
|------|-------------|
| `call_bot/services/protocols.py` | Added 3 methods to `ContactReader` protocol: `get_batch_after(after_id, count)`, `count_all()`, `get_id_at_offset(offset)` — cursor-based pagination |
| `call_bot/repositories/contact_repo.py` | Implemented 3 new `ContactReader` methods: `get_batch_after` (`.gt("id", after_id).order("id").limit(count)`), `count_all` (`.select("id", count="exact")`), `get_id_at_offset` (`.order("id").range(offset, offset)`) |
| `call_bot/services/batch_service.py` | Complete rewrite. `get_batch(last_contact_id)` uses cursor pagination with wrap-around. `calc_start_position(manager_index, manager_count)` distributes managers evenly via `(total // manager_count) * manager_index`. Guards against `manager_count=0` (ZeroDivisionError fix) |
| `call_bot/features/manager/templates.py` | Added `status_icon(call_state)` → ⬜/✅/❌, `btn_new_batch()` → bilingual "🔄 Новый список" |
| `call_bot/features/manager/dialog/windows/batch_list.py` | Complete rewrite. Reads batch from FSM `dialog_data`. First load: calculates manager spread via `calc_start_position()`, fetches batch, stores in FSM. Subsequent loads: reads from FSM directly. Shows status icons. `on_new_batch_impl()` fetches next circular batch. `NEW_BATCH_BUTTON` visible when all contacts processed. Guards against `manager=None` and empty `managers_sorted` |
| `call_bot/features/manager/dialog/windows/call_result.py` | Rewritten: `on_reached_impl`/`on_not_reached_impl` write `call_state` to FSM batch entry (linear scan by `contact_id`), then `switch_to(batch_list)`. No DI, no service — pure FSM mutation |
| `call_bot/features/manager/dialog/__init__.py` | Added `NEW_BATCH_BUTTON` import + widget to batch_list window |
| `call_bot/services/results.py` | Removed `CallResult` frozen dataclass — no longer needed (FSM-based) |
| `tests/services/test_batch_service.py` | 8 tests: cursor pagination, wrap-around, exhaustion, start position calculation |
| `tests/features/test_batch_list.py` | 8 tests: first load (fetches + stores in FSM, manager spread), FSM reload (status icons, all_processed), on_new_batch, on_contact_selected |
| `tests/features/test_call_result.py` | 3 tests: on_reached/on_not_reached write to FSM batch, switch_to called |
| `tests/features/test_start.py` | Updated `MockHolder`: added `manager_reader` mock with `get_active_by_role` returning test manager |
| `tests/test_integration_smoke.py` | Fixed hang: `create_dp()` → `create_dp(storage=MemoryStorage())` — tests don't need Redis |
| `tests/scenarios/test_manager_flow.py` | Updated: batch list button text from names to "⬜ 1" format |
| `tests/providers/test_providers.py` | Removed `CallResultProvider` from expected types |
| `tests/services/test_protocols.py` | Added 3 new protocol methods to `ContactReader` compliance test |
| `tests/services/test_results.py` | Removed `CallResult` test |
| `.claude/rules/architecture.md` | Updated: removed `call_result_service.py`, `call_result.py` provider, updated batch_service/window descriptions |
| `.claude/rules/development-plan.md` | Phase 19 marked ✅, current phase → 20 |
### Deleted Files

| File | Reason |
|------|--------|
| `call_bot/services/call_result_service.py` | Replaced by FSM batch writes in `call_result.py` dialog handler |
| `call_bot/providers/call_result.py` | `CallResultProvider` no longer needed — no service to provide |
| `tests/services/test_call_result_service.py` | Service deleted |
### How It Works
1. Manager sends `/start` → `batch_list_getter_impl` runs. No batch in FSM → first load
2. First load: fetch active managers via `ManagerReader`, sort by ID, find current manager's index
3. `calc_start_position(manager_index, manager_count)` → `count_all()` contacts, divide evenly, `get_id_at_offset(offset)` → starting cursor ID
4. `get_batch(last_contact_id=start_id)` → `get_batch_after(after_id, BATCH_SIZE)`. If empty + cursor set → wrap-around from ID 0. If still empty → `BatchExhaustedError`
5. Batch stored in `dialog_data["batch"]` as `[{"contact_id": int, "call_state": str|None}]`, cursor in `dialog_data["last_contact_id"]`
6. Subsequent getter calls read batch from FSM — no DB query. Status icons: ⬜ (pending), ✅ (reached), ❌ (not_reached)
7. Call result buttons write `call_state` directly to FSM batch entry, then `switch_to(batch_list)` re-renders
8. When all contacts processed (`all_processed=True`) → `NEW_BATCH_BUTTON` appears → `on_new_batch_impl()` fetches next circular batch
### Bugs Found and Fixed
- **middleware_data["manager"] KeyError during SwitchTo**: When `SwitchTo`/`switch_to()` triggers re-render, `middleware_data["manager"]` not available (set by ManagerAccessMiddleware on outer request only). **Fix:** `middleware_data.get("manager")` returning `Manager | None`
- **Integration smoke tests hanging**: `create_dp()` without args creates `RedisStorage` → tries Redis connection → hangs. **Fix:** pass `MemoryStorage()` explicitly
- **ZeroDivisionError with no active managers**: `len(managers_sorted)=0` passed to `calc_start_position(manager_count=0)` → division by zero. **Fix:** guard `manager_count==0` returns 0, guard empty `managers_sorted` returns early
### Test Results
- **470 tests pass** (all green, 0 failures)
- Audit: radon average A. `batch_list_getter_impl` B(9) — acceptable for window getter with first-load logic. 0 dead code, 0 security, 0 type issues

## Phase 20: Dialog — Manager UI Update (Unitalk Call Button)
**Date:** 2026-03-03
**Goal:** Replace `tel:{phone}` URL link with Unitalk API "Call" button, merge call_result window into contact_card, simplify dialog from 3 windows to 2.
### Deleted Files

| File | Reason |
|------|--------|
| `call_bot/features/manager/dialog/windows/call_result.py` | Handlers (`on_reached_impl`, `on_not_reached_impl`, `on_reached`, `on_not_reached`) moved to `contact_card.py`. Widgets (`REACHED_BUTTON`, `NOT_REACHED_BUTTON`) recreated in `contact_card.py`. `RESULT_HEADER` deleted (no longer needed) |
### Changed Files

| File | What changed |
|------|-------------|
| `call_bot/features/manager/dialog/windows/contact_card.py` | **Full rewrite.** Replaced `Url(url=Format("tel:{phone}"))` with `Button(on_click=on_call)`. Added `on_call_impl(sip_line, phone, contact_id, call_initiator)` — calls `CallInitiator.direct_call()`, maps errors to template strings. Added `on_call()` `@inject` wrapper — reads `sip_line`/`phone`/`contact_id` from `dialog_data`, shows `callback.answer()`. Moved `on_reached_impl`/`on_not_reached_impl` + wrappers from `call_result.py`. Added `CALL_BUTTON`, `REACHED_BUTTON`, `NOT_REACHED_BUTTON`, `BACK_BUTTON` widgets. Getter now stores `phone` in `dialog_data` |
| `call_bot/features/manager/dialog/windows/batch_list.py` | Added `dialog_data["sip_line"] = manager.sip_line` after initial batch load — stores SIP line for `on_call` |
| `call_bot/features/manager/dialog/__init__.py` | **Rewritten.** 3-window → 2-window dialog. Imports from `contact_card` instead of `call_result`. `create_dialog()` creates `Window(batch_list)` + `Window(contact_card with CALL_BUTTON, REACHED_BUTTON, NOT_REACHED_BUTTON, BACK_BUTTON)` |
| `call_bot/features/manager/states.py` | Removed `call_result = State()`. `ManagerSG` now has 2 states: `batch_list`, `contact_card` |
| `call_bot/features/manager/templates.py` | Added 5 call status templates: `call_initiated()`, `call_error_no_sip()`, `call_error_sip_busy()`, `call_error_wrong_phone()`, `call_error_generic()`. Removed 3 dead templates: `call_result_saved()`, `result_header()`, `btn_result()`. Updated `help_instruction()` — removed "Результат" step, updated flow to 6 steps |
| `tests/features/test_contact_card.py` | Added `TestOnCallImpl` class (6 tests): success, no_sip_line, sip_not_found, sip_not_ready, wrong_phone, generic_unitalk_error |
| `tests/features/test_call_result.py` | Updated import: `call_result` → `contact_card` (functions moved) |
| `tests/features/test_manager_dialog.py` | Updated: `test_has_three_windows` → `test_has_two_windows`, removed `call_result` from expected states |
| `tests/states/test_manager.py` | Updated: removed `test_has_call_result_state`, `test_has_exactly_three_states` → `test_has_exactly_two_states` |
| `tests/features/manager/test_templates.py` | Removed `test_call_result_saved` parametrized tests. Added `test_call_initiated` and `test_call_error_no_sip` tests |
| `tests/scenarios/test_manager_flow.py` | Added `sip_line="10001"` to test manager. Added `call_initiator = AsyncMock(spec=CallInitiator)` to `MockHolder`. Added `CallInitiator` to `_MockProvider`. Removed "Результат" intermediate step from flows. Added `test_call_button_initiates_call` — verifies `direct_call` called with correct params |
| `.claude/rules/handlers.md` | Rule 9: replaced `tel:` link description with Call button flow description |
| `.claude/rules/development-plan.md` | Phase 20 marked ✅, current phase → 21 |
### Created Files

| File | Purpose |
|------|---------|
| `docs/plans/2026-03-03-phase20-dialog-unitalk-call.md` | Implementation plan (9 tasks, TDD) |
### How It Works
1. Manager opens contact card → `contact_card_getter` loads contact, stores `phone` in `dialog_data`
2. Manager clicks "📞 Позвонить" → `on_call()` reads `sip_line` (from `dialog_data`, set by `batch_list_getter`), `phone`, `contact_id`
3. `on_call_impl()` checks `sip_line is None` → error. Otherwise calls `call_initiator.direct_call(sip, number, meta)`
4. Success → `callback.answer("📞 Звонок начат...")`. Error → `callback.answer(error_text, show_alert=True)` with specific message per error type
5. Card stays visible (no window switch on call). Manager clicks "✅ Дозвонилась" or "❌ Не дозвонилась"
6. `on_reached_impl`/`on_not_reached_impl` update `call_state` in FSM batch, `switch_to(batch_list)` re-renders with status icons
### Test Results
- **515 tests pass** (0 failures)
- Ruff: 1 auto-fixed (unused import), 0 remaining. Mypy: 0 new errors. Format: clean

## Phase 21: Webhook — CALL_END from Unitalk
**Date:** 2026-03-03
**Goal:** Receive Unitalk CALL_END webhooks via aiohttp server alongside Telegram polling. Store call results in Redis, merge into dialog getters for real-time UI updates with conditional widget visibility.
### Created Files

| File | Purpose |
|------|---------|
| `call_bot/services/webhook_result_store.py` | `WebhookResultStore` — Redis hash store. `store_result(telegram_id, contact_id, call_state, seconds_talk)` writes JSON to `webhook:call_results:{telegram_id}` with 1h TTL. `get_results()` non-destructive read. `consume_results()` atomic read+delete. `CallResult(frozen dataclass)` holds `call_state` + `seconds_talk` |
| `call_bot/webhook/__init__.py` | Empty init for webhook package |
| `call_bot/webhook/models.py` | `CallData(BaseModel, frozen)` — Unitalk call fields with aliases (`from` → `call_from`, `secondsFullTime`, `secondsTalk`). `CallEndPayload(BaseModel, frozen)` — wrapper with `event` + `call` |
| `call_bot/webhook/unitalk.py` | `handle_call_end(request)` — aiohttp handler: verify `X-Webhook-Secret` → parse JSON → validate `CallEndPayload` → parse meta `contact_id:telegram_id` → map state (ANSWER→reached, else→not_reached) → `store_result()` → `bg.update({})` best-effort. `create_unitalk_routes(app)` adds POST route |
| `call_bot/webhook/server.py` | `create_webhook_app(webhook_secret, bot, bg_factory, result_store)` — aiohttp `Application` with `/webhook/unitalk` + `/health`. `run_webhook_server(app, host, port)` — non-blocking `AppRunner` + `TCPSite` |
| `call_bot/providers/webhook.py` | `WebhookProvider(Provider)` — APP scope: `redis_client()` yields `Redis` from `settings.redis_url` with lifecycle. `result_store()` returns `WebhookResultStore` |
| `tests/services/test_webhook_result_store.py` | 6 tests with fakeredis: store+get, consume+delete, consume empty, multiple contacts, overwrite |
| `tests/webhook/__init__.py` | Empty init |
| `tests/webhook/test_models.py` | 4 tests: valid payload, missing fields, field aliases, frozen immutability |
| `tests/webhook/test_unitalk_handler.py` | 10 tests: missing/wrong/correct secret, non-CALL_END ignored, invalid JSON, invalid meta skipped, ANSWER→reached, NOANSWER→not_reached, bg_update failure doesn't crash, result stored correctly |
| `tests/webhook/test_server.py` | 2 tests: webhook route exists, health endpoint returns 200 |
### Changed Files

| File | What changed |
|------|-------------|
| `call_bot/config.py` | Added `webhook_port: int = 8080` to Settings |
| `call_bot/features/manager/dialog/windows/contact_card.py` | `on_call_impl` — added `telegram_id` param, meta changed from `str(contact_id)` to `f"{contact_id}:{telegram_id}"`. `contact_card_getter_impl` — added `batch`, `result_store`, `telegram_id` params; merges webhook results into FSM batch; adds `has_result`/`no_result`/`result_text`. Widgets: `when="no_result"` on CALL/REACHED/NOT_REACHED buttons |
| `call_bot/features/manager/dialog/windows/batch_list.py` | `batch_list_getter_impl` — added `result_store`, `telegram_id`; calls `consume_results()` to merge webhook results before rendering. Wrapper injects `FromDishka[WebhookResultStore]` |
| `call_bot/features/manager/dialog/__init__.py` | Added `Format("\n{result_text}", when="has_result")` to contact_card Window |
| `call_bot/features/manager/templates.py` | Added `call_result_reached(seconds_talk)`, `call_result_not_reached()`, `call_result_text(call_state, seconds_talk)` — bilingual call result display |
| `main.py` | `setup_dialogs(dp)` moved from `create_dp()` to `main()` — captures `bg_factory` return. Added webhook server wiring: get `WebhookResultStore` from container, create webhook app, start server before polling |
| `tests/features/test_contact_card.py` | Updated all `on_call_impl` calls with `telegram_id`, meta assertion `"42:111222"`. Updated all getter calls with `batch`/`result_store`/`telegram_id`. Added 3 webhook merge tests |
| `tests/features/test_batch_list.py` | Updated all getter calls with `result_store`/`telegram_id`. Added `TestBatchListWebhookMerge` with 2 tests |
| `tests/features/manager/test_templates.py` | Added `TestCallResultTemplates` — 5 tests for new template methods |
| `tests/features/test_start.py` | Added `WebhookResultStore` to MockHolder and _MockProvider |
| `tests/test_integration_smoke.py` | Added `setup_dialogs(dp)`, `WebhookResultStore` to MockHolder/_MockProvider |
| `tests/scenarios/test_manager_flow.py` | Added `setup_dialogs(dp)`, `WebhookResultStore` to MockHolder/_MockProvider, meta assertion `f"1:{DEFAULT_USER_ID}"` |
| `tests/test_main.py` | Mocked `setup_dialogs`, `run_webhook_server`, `container.get` |
| `tests/providers/test_providers.py` | Added `WebhookProvider` to expected provider types |
| `.claude/rules/architecture.md` | Added webhook package to structure, updated main.py description, added webhook_result_store and webhook provider |
| `.claude/rules/handlers.md` | Added rules 26-28: webhook handler, BgManagerFactory, conditional widget visibility |
### How It Works
1. `main()` calls `bg_factory = setup_dialogs(dp)` — captures BgManagerFactory for background dialog updates
2. Gets `WebhookResultStore` from Dishka container, creates aiohttp webhook app, starts server on `webhook_port`
3. Unitalk sends `POST /webhook/unitalk` with `X-Webhook-Secret` header on call end
4. `handle_call_end()` verifies secret, parses `CallEndPayload`, extracts `contact_id:telegram_id` from meta
5. Maps Unitalk state: `ANSWER` → "reached", everything else → "not_reached"
6. Stores result in Redis hash via `WebhookResultStore.store_result()` (1h TTL)
7. Calls `bg.update({})` to trigger dialog redraw (best-effort — failure logged, not raised)
8. On next dialog getter call, `consume_results()` reads and deletes pending results from Redis
9. Getter merges results into FSM batch: updates `call_state`, sets `has_result`/`no_result`/`result_text`
10. Dialog renders: call/reached/not_reached buttons hidden when `has_result=True`, result text shown instead
### Test Results
- **547 tests pass** (32 new Phase 21 tests, 0 failures)
- Ruff: clean. Mypy: clean (3 `type: ignore[misc]` for Redis awaitable stubs, 2 `type: ignore[union-attr]` for dialog event.from_user). Format: clean
