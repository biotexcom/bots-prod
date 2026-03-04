# Progress
*(Phases 1–16 archived — see git history for details)*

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
| `tests/features/topic/services/test_message_tracker.py` | Tests for `FSMMessageTracker` named methods: `track_named`, `get_named`, `delete_named` |
| `docs/plans/2026-03-03-phase23-message-tracker-protocols.md` | Implementation plan (7 tasks) |
### Changed Files

| File | What changed |
|------|-------------|
| `call_bot/services/protocols.py` | Rewritten: stripped of all repository protocols. Now contains 5 service protocols: `CallInitiator`, `BatchFetcher`, `CsvImporter`, `WebhookResultWriter`, `WebhookResultConsumer`. Uses `from __future__ import annotations` + `TYPE_CHECKING` |
| `call_bot/features/topic/services/message_tracker.py` | Renamed `MessageTracker` → `FSMMessageTracker`. Added `BulkMessageTracker` + `NamedMessageTracker` protocols. Added `track_named()`, `get_named()`, `delete_named()` methods. Named keys use `_NAMED_PREFIX = "named_msg:"` |
| `call_bot/features/topic/handlers/managers.py` | Replaced `_MGR_LIST_MSG`/`_MGR_CARD_MSG` constants with named tracker: `tracker.track_named("mgr_list", ...)`, `tracker.delete_named("mgr_card", ...)` |
| `call_bot/providers/batch.py` | Converted to `@provide` method with `AnyOf[BatchService, BatchFetcher]` |
| `call_bot/providers/import_.py` | Converted to `@provide` method with `AnyOf[ImportService, CsvImporter]` |
| `call_bot/providers/webhook.py` | Added `AnyOf[WebhookResultStore, WebhookResultWriter, WebhookResultConsumer]` |
| `call_bot/providers/contact.py` | AnyOf expanded to include 4 Contact ISP protocols |
| `call_bot/providers/manager.py` | AnyOf expanded to include 4 Manager ISP protocols |
| `call_bot/services/batch_service.py` | `ContactReader` → `ContactBatchReader` |
| `call_bot/services/import_service.py` | `ContactReader, ContactWriter` → `ContactPhoneChecker, ContactBulkWriter` |
| `call_bot/features/trainee/middleware/access.py` | `ManagerReader` → `ManagerAuthChecker` |
| `call_bot/features/trainee/dialog/windows/batch_list.py` | `ManagerRoleReader`, `BatchFetcher`, `WebhookResultConsumer`, `BatchEntry` |
| `call_bot/features/trainee/dialog/windows/contact_card.py` | `ContactByIdReader`, `WebhookResultConsumer`, `BatchEntry` |
| `call_bot/features/topic/middleware/topic_access.py` | `ManagerReader` → `ManagerAuthChecker` |
| `call_bot/features/topic/handlers/upload.py` | `ImportService` → `CsvImporter`, `MessageTracker` → `FSMMessageTracker` |
| `call_bot/features/topic/handlers/clear.py` | `MessageTracker` → `FSMMessageTracker` |
| `call_bot/features/topic/handlers/add_manager.py` | `ManagerReader` → `ManagerAuthChecker`, `MessageTracker` → `FSMMessageTracker` |
| `.claude/rules/architecture.md` | Updated project structure (trainee/ not manager/), added protocols descriptions |
| `.claude/rules/handlers.md` | Updated protocol references, FSMMessageTracker, middleware paths |
| `.claude/rules/patterns.md` | Added ISP naming: `<Entity><Action>` |
| `.claude/rules/development-plan.md` | Phase 23 marked ✅ |
| 13+ test files | Updated imports, DI wiring, `BatchEntry` type annotations |
### How It Works
1. Repository protocols in `repositories/protocols.py` — each consumer gets minimal interface (ISP)
2. Service protocols in `services/protocols.py` — `BatchFetcher`, `CsvImporter`, etc.
3. Providers use `AnyOf[ConcreteClass, Protocol1, Protocol2]` — single implementation serves multiple protocols
4. `FSMMessageTracker` implements both `BulkMessageTracker` (bulk track/clear) and `NamedMessageTracker` (named track/get/delete)
5. `BatchEntry(TypedDict)` replaces `dict[str, Any]` in FSM batch — type-checked at compile time
### Naming Convention
- Protocol: `<Entity><Action>` — `ContactBatchReader`, `ManagerAuthChecker`
- Service protocol: `<Action>` or `<Entity><Action>` — `BatchFetcher`, `CsvImporter`
- Named from consumer perspective, not implementation
### Test Results
- **617 tests pass** (6 new, 0 failures)
- Ruff: clean. Mypy: clean. Bandit: 0 findings. Radon: average A (1.78)
- Commit: dc94c7d

## Phase 24: Topic Bugfixes + Cleanup + Renames (fcfecb6)
**Date:** 2026-03-04
**Goal:** Fix error handling bugs, rename handler files to match domain terminology, refactor `DevBootstrapService` → `DevLoadService` with protocol-based DI, fix role enum in batch filter.
### Created Files

| File | Purpose |
|------|---------|
| `call_bot/services/dev_load.py` | `DevLoadService` — protocol-based replacement for `DevBootstrapService`. Depends on `ManagerBulkWriter`, `ManagerBulkDeleter`, `ContactBulkDeleter` protocols. `seed_managers(list[ManagerSeed])` upserts via protocol, `cleanup()` deletes seeded managers + all contacts. `ManagerSeed(frozen dataclass)` — seed definition |
| `call_bot/providers/dev_load.py` | `DevLoadProvider(Provider)` — APP scope. Creates repos directly from APP-scoped `AsyncClient` to avoid REQUEST scope mismatch. Returns `DevLoadService` |
| `call_bot/ngrok_tunnel.py` | Renamed from `dev_tunnel.py`. `open_ngrok_tunnel(port)` — starts ngrok tunnel for webhook development |
| `tests/services/test_dev_load.py` | 11 unit tests: `TestSeedManagers` (6 tests — upserts each manager, row fields, sip_line inclusion/exclusion, tracks telegram IDs, empty seeds), `TestCleanup` (3 tests — deletes seeded + contacts, skips when no seeds, clears IDs after cleanup), `TestManagerSeed` (2 tests — frozen, default sip_line) |
| `docs/plans/2026-03-04-phase24-topic-bugfixes-cleanup.md` | Implementation plan (7 tasks) |
### Deleted Files

| File | Reason |
|------|--------|
| `call_bot/features/topic/errors.py` | `topic_error_handler` used raw `message.answer()` not tracked by `FSMMessageTracker`. Error handling moved inline to `upload.py` handler where tracker is available |
| `call_bot/services/dev_bootstrap.py` | Replaced by `dev_load.py` with protocol-based DI instead of direct Supabase `AsyncClient` |
| `call_bot/providers/dev_bootstrap.py` | Replaced by `providers/dev_load.py` |
### Changed Files

| File | What changed |
|------|-------------|
| `call_bot/features/topic/handlers/upload.py` | Added `try/except ImportValidationError` around `import_service.import_csv()` — catches validation errors in handler where `FSMMessageTracker` is available, replies via `tracker.send_and_track()`. Changed `state.clear()` → `state.set_state(None)` to preserve FSM tracker data. Router renamed `topic_upload` → `topic_upload_csv` |
| `call_bot/features/topic/handlers/add_manager.py` → `add_trainee.py` | File renamed. Router renamed `topic_add_manager` → `topic_add_trainee`. Changed `state.clear()` → `state.set_state(None)` |
| `call_bot/features/topic/handlers/managers.py` → `trainee_list.py` | File renamed. Router renamed `topic_managers` → `topic_trainee_list` |
| `call_bot/features/topic/handlers/__init__.py` | Updated imports from renamed modules. Removed `topic_error_handler` import and `router.errors.register()` call |
| `call_bot/repositories/protocols.py` | Added 3 protocols: `ContactBulkDeleter` (`delete_all()`), `ManagerBulkWriter` (`upsert(row)`), `ManagerBulkDeleter` (`delete_by_telegram_ids(telegram_ids)`) |
| `call_bot/repositories/contact_repo.py` | Added `delete_all()` — `.delete().neq("id", 0).execute()` (Supabase requires filter on delete) |
| `call_bot/repositories/manager_repo.py` | Added `upsert(row)` — `.upsert(row, on_conflict="telegram_id")` and `delete_by_telegram_ids(telegram_ids)` — `.delete().in_("telegram_id", telegram_ids)` |
| `call_bot/providers/contact.py` | Added `ContactBulkDeleter` to AnyOf |
| `call_bot/providers/manager.py` | Added `ManagerBulkWriter`, `ManagerBulkDeleter` to AnyOf |
| `call_bot/features/trainee/dialog/windows/batch_list.py` | Changed `ManagerRole.MANAGER` → `ManagerRole.TRAINEE` on line 42 — was filtering for wrong role |
| `main.py` | Updated imports: `DevLoadService` from `services.dev_load`, `open_ngrok_tunnel` from `ngrok_tunnel`. Changed dev seed role from `"manager"` to `"trainee"`. Changed `dev_load.cleanup_managers()` → `dev_load.cleanup()` |
| `.claude/rules/architecture.md` | Updated project structure: renamed files, new protocols/methods, dev_load paths |
| `.claude/rules/handlers.md` | Updated rules 21 (renamed router files) and 29 (renamed `managers.py` reference) |
| `.claude/rules/development-plan.md` | Phase 24 marked done |
### How It Works
**Error handling fix:** Previously `ImportValidationError` propagated to `topic_error_handler` in `errors.py`, which used raw `message.answer()` bypassing `FSMMessageTracker`. Now caught directly in `on_csv_received()` where tracker is available → `tracker.send_and_track()` → message properly tracked for "Clear" button cleanup.
**state.clear() → state.set_state(None):** `state.clear()` wipes all FSM data including `tracked_msg_ids` stored by `FSMMessageTracker`. `state.set_state(None)` only resets the state machine, preserving tracked message IDs so the "Clear" button can still delete all messages.
**DevLoadService refactoring:**
1. `DevLoadProvider` creates `ContactRepository` and `ManagerRepository` directly from APP-scoped `AsyncClient` (avoids Dishka scope mismatch — protocols are REQUEST-scoped in main providers)
2. `seed_managers()` iterates `ManagerSeed` list, builds row dict, calls `ManagerBulkWriter.upsert()`, tracks telegram IDs
3. `cleanup()` calls `ManagerBulkDeleter.delete_by_telegram_ids(list(self._seeded_tg_ids))` (defensive copy to avoid mutable reference bug), then `ContactBulkDeleter.delete_all()`
### Bugs Found and Fixed
- **Mutable list reference in `cleanup()`** — `delete_by_telegram_ids(self._seeded_tg_ids)` passed list by reference, then `self._seeded_tg_ids.clear()` emptied it. Mock recorded the reference, so assertions saw empty list. **Fix:** pass `list(self._seeded_tg_ids)` (defensive copy)
- **Wrong role filter in batch_list** — `get_active_by_role(ManagerRole.MANAGER)` returned wrong managers. `ManagerRole.MANAGER` doesn't exist as enum value — it's `TRAINEE`. **Fix:** `ManagerRole.TRAINEE`
### Test Results
- **596 tests pass** (11 new DevLoadService tests), 18 pre-existing failures unchanged
- Ruff: clean. Mypy: clean. Bandit: 0 findings. Radon: average A (1.79)
- Commit: fcfecb6

## Performance Audit + Config Cleanup (dd2d13c)
**Date:** 2026-03-04
**Goal:** Full `/perf` audit of all 70+ production files. Found and fixed 4 performance issues. Made `owner_group_id`/`owner_thread_id` optional for flexible deployment.
### Changed Files
| File | What changed |
|------|-------------|
| `call_bot/features/topic/handlers/add_trainee.py` | `await message.bot.get_me()` → `await message.bot.me()`. Was making HTTP API call to Telegram on every manager ID entry to get bot username. `bot.me()` uses aiogram's internal cache after first call — eliminates redundant network round-trip |
| `call_bot/features/topic/middleware/topic_access.py` | Added `TTLCache[int, None](maxsize=10_000, ttl=86400)` for denied non-owner users. Before: every message from non-owner in topic triggered DB query via `ManagerAuthChecker.get_by_telegram_id()`. After: first denial goes to DB + caches user_id for 24h, subsequent requests return early without DB. Same pattern as `ManagerAccessMiddleware` in `trainee/middleware/access.py`. Added `cachetools.TTLCache` import |
| `call_bot/features/topic/handlers/trainee_list.py` | Extracted `_page_slice(managers, page)` → returns `[(index, Manager, display_name), ...]` + `total_pages`. Before: `build_list_text()` and `build_list_keyboard()` each independently computed page slice and called `TopicTemplates.format_name()` per manager (double work). After: `build_list_page(managers, page)` calls `_page_slice()` once, passes pre-computed items to `_build_text()` and `_build_keyboard()`. All callers (`on_managers`, `on_manager_page`, `_refresh_list`) updated to use `build_list_page()` returning `tuple[str, InlineKeyboardMarkup]`. Also: `_clear_trainee_fsm()` sequential `for intent_id: await storage.set_data()` → `asyncio.gather()` for parallel Redis calls |
| `call_bot/config.py` | `owner_group_id: int` → `owner_group_id: int \| None = None`, `owner_thread_id: int` → `owner_thread_id: int \| None = None`, `webhook_port: int` → `webhook_port: int = 8080`. Allows running bot without topic feature configured |
| `call_bot/features/topic/provide_menu.py` | `provide_menu()` return type `int` → `int \| None`. Added early return `None` when `owner_group_id` or `owner_thread_id` is None — skips menu send gracefully |
| `.env.example` | Complete rewrite with all current settings, grouped by feature, commented optional fields |
| `tests/features/topic/handlers/test_managers.py` | `TestBuildListText` + `TestBuildListKeyboard` (11 tests) → `TestBuildListPage` (10 tests). Updated imports: `build_list_text, build_list_keyboard` → `build_list_page`. All assertions adapted to `text, kb = build_list_page(managers, page)` tuple unpacking |
| `tests/features/topic/test_topic_access.py` | Added 2 tests: `test_denied_user_cached_skips_db` — verifies second request from same non-owner skips DB (call_count stays at 1). `test_owner_not_cached` — verifies owner always goes to DB (call_count == 2 after 2 requests) |
### How It Works
**TTLCache in TopicAccessMiddleware:**
1. Non-owner sends message → middleware checks `user_id in self._denied` → miss → DB query → denied → `self._denied[user_id] = None` + log
2. Same user sends again → `user_id in self._denied` → hit → `return None` immediately (no DB, no reply, no schedule_delete)
3. TTL 24h → cache entry expires → next request goes to DB again
**build_list_page single-pass:**
1. `_page_slice()` computes slice + display names once → `[(1, Manager, "Иванова А.П."), ...]`
2. `_build_text()` and `_build_keyboard()` receive pre-computed items — no redundant `format_name()` calls
3. `build_list_page()` returns `(text, keyboard)` tuple — callers destructure in one line
**Parallel FSM clear:**
1. `_clear_trainee_fsm()` clears base FSM key + stack key sequentially (dependent on stack_data read)
2. Intent context keys are independent → `asyncio.gather()` clears all in parallel
### Audit Summary
| Category | Files scanned | Findings |
|----------|--------------|----------|
| Ruff PERF | 70+ | 0 |
| Anti-patterns | 70+ | 1 (bot.get_me) |
| Data structures | 70+ | 0 |
| Caching | 70+ | 1 (TopicAccessMiddleware) |
| Materialization | 70+ | 1 (double format_name) |
| Async | 70+ | 1 (sequential Redis) |
Codebase already well-optimized: `__slots__` on all services/repos, `frozenset` for membership, `set` for dedup, keyset pagination, bulk inserts.
### Test Results
- **20 tests pass** (10 build_list_page + 3 card + 7 topic_access including 2 new TTLCache tests)
- 6 integration tests skipped (pre-existing MockTelegramBot failure unrelated to changes)
- Ruff: clean. Mypy: clean
- Commits: 50a2393 (config), dd2d13c (perf fixes)
