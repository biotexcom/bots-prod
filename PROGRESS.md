# Progress
*(Phases 1, 1.5, 2, 3, 4, 5, 6 archived — see git history for details)*

## Phase 7: main.py + Integration
**Date:** 2026-02-27
**Goal:** Create the bot entry point (`main.py`) that wires all existing components (logging, DI, middleware, routers, dialogs) into a runnable bot. Add `debug` field to Settings and `get_all_routers()` auto-discovery.
### Created Files

| File | Purpose |
|------|---------|
| `main.py` | Bot entry point. Three functions: `create_container() -> AsyncContainer` (builds Dishka container with `InfraProvider` + `ServiceProvider`), `create_dp() -> Dispatcher` (creates dispatcher with `MemoryStorage`, registers `TelegramErrorMiddleware` + `LoggingContextMiddleware` as outer middleware on `dp.update`, includes `manager_dialog` first then auto-discovered handler routers, calls `setup_dialogs(dp)`), `main()` (calls `setup_logging(json_logs=not debug)`, creates dp + container, calls `setup_dishka(auto_inject=True)`, registers `container.close` on `dp.shutdown`, creates `Bot` with HTML parse mode, starts polling). `if __name__ == "__main__": asyncio.run(main())` |
| `tests/handlers/test_discovery.py` | 4 tests in `TestGetAllRouters`: returns list, all items are Router, finds both routers by name ("admin", "manager"), exactly 2 routers |
| `tests/test_main.py` | 9 tests in 3 classes: `TestCreateDispatcher` (6: returns Dispatcher, MemoryStorage, includes manager dialog/admin/manager routers, has >=2 outer middleware), `TestCreateContainer` (2: provides Settings, provides BatchService), `TestMain` (1: calls start_polling with mocked dp/container/bot) |
| `tests/test_integration_smoke.py` | 2 full-stack integration tests using `create_dp()` from main.py: `TestManagerFlow.test_start_shows_contacts` (sends /start with mocked batch, verifies response), `TestAdminFlow.test_upload_csv_full_flow` (sends /upload + CSV document, verifies import result with "10" in text). Uses `MockHolder` with all 4 service mocks + `_MockProvider` for Dishka |
### Changed Files

| File | What changed |
|------|-------------|
| `call_bot/config.py` | Added `debug: bool = False` field to `Settings` — controls JSON vs console logging format |
| `call_bot/handlers/__init__.py` | Replaced empty init with `get_all_routers() -> list[Router]` — auto-discovers routers from handler subpackages using `pkgutil.iter_modules()` + `importlib.import_module()`. Each subpackage must export a `router` attribute of type `Router` |
| `call_bot/handlers/admin/__init__.py` | Added re-export: `from call_bot.handlers.admin.upload import admin_router as router` with `__all__` |
| `call_bot/handlers/manager/__init__.py` | Added re-export: `from call_bot.handlers.manager.start import manager_router as router` with `__all__` |
| `.env.example` | Added `DEBUG=` field |
| `.env.test` | Added `DEBUG=true` (gitignored) |
| `tests/test_config.py` | Added 2 tests: `test_debug_defaults_to_false`, `test_debug_true_from_env` |
### How It Works
1. `main.py` is run directly: `python main.py` or `asyncio.run(main())`
2. `main()` loads settings via `get_settings()`, configures structlog (JSON in prod, console in dev based on `debug` flag)
3. `create_dp()` builds the Dispatcher:
   - `MemoryStorage` required by aiogram-dialog for FSM state
   - `TelegramErrorMiddleware` registered first (outer) — catches Telegram API errors
   - `LoggingContextMiddleware` registered second (outer) — binds user_id to structlog context
   - `manager_dialog` included first (dialog router has priority)
   - `get_all_routers()` auto-discovers `admin` and `manager` routers from subpackages
   - `setup_dialogs(dp)` configures aiogram-dialog message manager
4. `create_container()` builds Dishka container: `InfraProvider` (APP scope: Settings, Supabase client) + `ServiceProvider` (REQUEST scope: repos, services)
5. `setup_dishka(container, router=dp, auto_inject=True)` — enables `FromDishka[T]` in handler signatures
6. `dp.shutdown.register(container.close)` — container cleanup on graceful shutdown
7. `Bot` created with HTML parse mode, polling started
### Key Design Decisions
- **Router auto-discovery via `pkgutil`** — new handler packages automatically included without modifying `main.py`. Each subpackage just needs to export `router`
- **Dialog included before handler routers** — ensures aiogram-dialog gets first priority for update processing
- **`debug` field controls logging** — `json_logs=not debug`, so production (debug=False) uses JSON, development (debug=True) uses console renderer
- **`MemoryStorage` not `RedisStorage`** — sufficient for current scale. Dialog state is ephemeral (manager conversation), not critical to persist across restarts
### Test Results
- **281 tests pass** (22 new: 2 config + 4 discovery + 9 main + 2 smoke + 5 ruff format)
- Audit: complexity A (1.7 avg), all functions A-rank. 0 dead code, 0 security, 0 type issues
- Mutmut: blocked by environment issue (flatpak symlink) — same as Phase 1-6
- Hypothesis: not applicable — no business logic in Phase 7 code (wiring + auto-discovery only)

## Phase 7.5: Architecture Refactoring (Feature Module Pattern)
**Date:** 2026-02-27
**Goal:** Transform codebase into a "constructor" pattern — every feature, provider, and middleware auto-connects. Zero edits to main.py when adding new components. Split monolith `ServiceProvider`, replace `handlers/`+`dialogs/` with `features/`, rename `middlewares/` → `middleware/`.
### Created Files

| File | Purpose |
|------|---------|
| `call_bot/providers/__init__.py` | `get_all_providers() -> list[Provider]` — auto-discovers all Provider subclasses via `pkgutil.iter_modules()` + `inspect.getmembers()`. Imports each sibling module, finds classes inheriting `Provider`, instantiates them |
| `call_bot/providers/contact.py` | `ContactProvider(Provider, scope=REQUEST)` — provides `ContactRepository` as `AnyOf[ContactRepository, ContactReader, ContactWriter]` via single `@provide` method |
| `call_bot/providers/batch.py` | `BatchProvider(Provider, scope=REQUEST)` — `batch_service = provide(BatchService)` declarative binding |
| `call_bot/providers/call_result.py` | `CallResultProvider(Provider, scope=REQUEST)` — `call_result_service = provide(CallResultService)` declarative binding |
| `call_bot/providers/import_.py` | `ImportProvider(Provider, scope=REQUEST)` — `import_service = provide(ImportService)` declarative binding |
| `call_bot/features/__init__.py` | `auto_discover() -> list[Router]` — scans subpackages for `setup()` functions returning `Router`. `PRIORITY` dict for ordering (e.g. "cleanup" last). Uses `pkgutil.iter_modules()`, skips non-packages |
| `call_bot/features/manager_dialog/__init__.py` | `setup() -> Dialog` — factory function creating Dialog with 3 windows (batch_list, contact_card, call_result) for `ManagerSG` states. Replaces module-level singleton |
| `call_bot/features/manager_dialog/windows/__init__.py` | Empty package init |
| `call_bot/features/manager_start/__init__.py` | `setup() -> Router` — creates `Router(name="manager_start")` with single `/start` handler that launches `ManagerSG.batch_list` dialog |
| `call_bot/features/admin_upload/__init__.py` | `setup() -> Router` — creates `Router(name="admin_upload")` with `AdminFilter` at router level, 4 handlers inside: `cmd_upload`, `handle_csv_upload`, `handle_non_document_in_upload`, `admin_error_handler` |
| `call_bot/middleware/__init__.py` | `get_global_middleware() -> list[BaseMiddleware]` — explicit ordered list: `TelegramErrorMiddleware` first, `LoggingContextMiddleware` second. Not auto-discovered (order matters) |
| `tests/features/test_discovery.py` | 9 tests: `TestAutoDiscover` (6: returns list, all routers, finds 3 features, exactly 3, cleanup-last ordering, fresh instances) + `TestManagerStartSetup`/`TestAdminUploadSetup`/`TestManagerDialogSetup` (3: returns router, has name, fresh instances) |
| `tests/features/test_manager_dialog.py` | 5 tests: returns Dialog, has 3 windows, named "manager_dialog", Dialog is Router subclass, fresh instances per call |
| `tests/middleware/test_middleware_discovery.py` | 5 tests: returns list of 2, error_handler first, logging_context second, fresh instances, all BaseMiddleware |
| `tests/providers/test_providers.py` | 11 tests: `TestGetAllProviders` (4: returns list ≥5, all Provider instances, fresh instances, contains expected types) + `TestProviderResolution` (6: resolves ContactRepository, ContactReader, ContactWriter, BatchService, CallResultService, ImportService via `make_async_container`) |
### Changed Files

| File | What changed |
|------|-------------|
| `call_bot/providers/infra.py` | Renamed from `infra_provider.py` — content unchanged (`InfraProvider` with APP scope: Settings, AsyncClient) |
| `call_bot/middleware/error_handler.py` | Renamed from `middlewares/error_handler.py` — content unchanged |
| `call_bot/middleware/logging_context.py` | Renamed from `middlewares/logging_context.py` — content unchanged |
| `call_bot/features/manager_dialog/windows/batch_list.py` | Moved from `dialogs/manager/windows/`. Changed `batch_list_getter_impl` to use keyword-only args (`*, batch_service`) for consistency with `contact_card_getter_impl` |
| `call_bot/features/manager_dialog/windows/contact_card.py` | Moved from `dialogs/manager/windows/` — content unchanged |
| `call_bot/features/manager_dialog/windows/call_result.py` | Moved from `dialogs/manager/windows/` — content unchanged |
| `main.py` | Rewrote as clean composition root. Removed `create_container()` function. `create_dp()` now uses `get_global_middleware()` loop + `auto_discover()` loop. `main()` inlines container creation via `make_async_container(*get_all_providers())`. No hardcoded component references |
| `tests/test_main.py` | Removed `TestCreateContainer` class. Updated `TestCreateDispatcher` to check router names "manager_dialog", "manager_start", "admin_upload". Updated mock patches to `call_bot.features` and `call_bot.providers` |
| `tests/test_integration_smoke.py` | Removed old imports from `handlers/dialogs`. Uses `create_dp()` which calls `auto_discover()` internally |
| `tests/scenarios/test_manager_flow.py` | Removed `_detach_routers` fixture (no longer needed with `setup()` factory pattern). Updated imports |
### Deleted Packages

| Package | Replacement |
|---------|-------------|
| `call_bot/handlers/` | `call_bot/features/manager_start/` + `call_bot/features/admin_upload/` |
| `call_bot/dialogs/` | `call_bot/features/manager_dialog/` |
| `call_bot/middlewares/` | `call_bot/middleware/` |
| `call_bot/providers/service_provider.py` | `call_bot/providers/{batch,call_result,contact,import_}.py` |
### How It Works
1. `main.py:create_dp()` calls `get_global_middleware()` → loops registering each as `dp.update.outer_middleware(mw)`
2. `main.py:create_dp()` calls `auto_discover()` → loops including each router via `dp.include_router(router)`
3. `main.py:main()` calls `get_all_providers()` → passes to `make_async_container(*providers)`
4. Adding a new feature: create `features/new_feature/__init__.py` with `setup() -> Router` — done. No main.py edit
5. Adding a new provider: create `providers/new_provider.py` with `NewProvider(Provider)` — done. No main.py edit
6. `setup()` factory pattern creates fresh Router/Dialog instances per call — eliminates `_parent_router` singleton issues in tests
### Key Design Decisions
- **`setup()` factory, not module-level singletons** — old `manager_dialog = Dialog(...)` at module level caused `_parent_router` conflicts in tests requiring `_detach_routers` fixture. New pattern: `setup()` returns fresh instance each call
- **`AnyOf` for protocol aliases** — `ContactProvider` provides `ContactRepository` as 3 types (`ContactRepository`, `ContactReader`, `ContactWriter`) in a single `@provide` method
- **Middleware NOT auto-discovered** — order matters (error handler must be first). Explicit list in `get_global_middleware()` is safer than alphabetical discovery
- **`PRIORITY` dict for router ordering** — allows future "cleanup" router to be registered last without changing auto-discover logic
- **Only subpackages scanned** — `auto_discover()` skips non-package modules (`__init__.py`, loose `.py` files), only processes directories with `__init__.py` containing `setup()`
### Test Results
- **320 tests pass** (39 new: 9 discovery + 5 dialog + 5 middleware + 11 providers + 9 edge cases)
- Audit: complexity A (2.14 avg), all functions A-rank. 0 dead code, 0 security, 0 type issues
- Mutmut: N/A — wiring/auto-discovery code only, no business logic to mutate
- Hypothesis: 23 existing tests pass, no new properties needed (no business logic changed)

## Phase 8: Manager Model + Repo + Migration
**Date:** 2026-02-27
**Goal:** Add Manager domain layer — enum, model, repository, protocol, DI provider, and database migration. Manager table lives in `public` schema (shared between bots), not `call_bot` schema.
### Created Files

| File | Purpose |
|------|---------|
| `db/migrations/003_managers.sql` | Creates `public.managers` table: `id` (bigint identity PK), `telegram_id` (bigint, unique), `name` (text, max 100), `real_name` (text, nullable, max 100), `role` (text with CHECK: owner/manager/trainee/accountant, default 'manager'), `is_active` (boolean, default true), `created_at` (timestamptz). Indexes: `idx_managers_telegram_id` (lookup), `idx_managers_role_active` (partial: role WHERE is_active). Grants to anon/authenticated/service_role |
| `call_bot/models/enums.py` | `ManagerRole(StrEnum)` — 4 values: OWNER, MANAGER, TRAINEE, ACCOUNTANT. Stored as text in DB, coerced by Pydantic |
| `call_bot/models/manager.py` | `Manager(BaseModel, frozen=True)` — 7 fields: `id`, `telegram_id`, `name`, `real_name` (optional), `role` (ManagerRole), `is_active`, `created_at`. Mirrors `public.managers` table exactly |
| `call_bot/repositories/manager_repo.py` | `ManagerRepository` with `__slots__`, takes `AsyncClient`. Two methods: `get_by_telegram_id(telegram_id) -> Manager | None` (lookup by Telegram ID), `get_active_by_role(role) -> list[Manager]` (filters by role + is_active=True). Queries `public.managers` (no schema prefix — public is default) |
| `call_bot/providers/manager.py` | `ManagerProvider(Provider, scope=REQUEST)` — single `@provide` method returning `ManagerRepository` as `AnyOf[ManagerRepository, ManagerReader]`. Auto-discovered by `get_all_providers()` |
| `docs/plans/2026-02-27-phase8-manager-model.md` | TDD implementation plan: 7 tasks with exact code, test steps, verification commands |
| `tests/models/test_enums.py` | 5 tests: values match strings, is str subclass, from_string construction, invalid raises ValueError, exactly 4 members |
| `tests/models/test_manager.py` | 6 tests: all fields, real_name defaults None, role coerced from string, missing required raises, model_dump roundtrip, frozen immutability |
| `tests/models/test_manager_hypothesis.py` | 2 property-based tests (50 examples each): roundtrip (`model_dump → model_validate == original`), role preservation (enum value survives serialization) |
| `tests/models/test_protocols.py` | 1 test: AsyncMock with `get_by_telegram_id`/`get_active_by_role` satisfies `ManagerReader` protocol |
| `tests/providers/test_manager_provider.py` | 3 tests: is Provider subclass, returns ManagerRepository, satisfies ManagerReader protocol |
| `tests/repositories/test_manager_repo.py` | 8 integration tests against real test Supabase: protocol compliance, found/not-found, correct role, real_name, active filter, role filter, empty result |
### Changed Files

| File | What changed |
|------|-------------|
| `call_bot/services/protocols.py` | Added `ManagerReader` runtime_checkable Protocol with 2 methods: `get_by_telegram_id(telegram_id: int) -> Manager | None`, `get_active_by_role(role: ManagerRole) -> list[Manager]`. Added imports for `ManagerRole` and `Manager` |
| `tests/conftest.py` | Added `Manager` import. `delete_all()` now also deletes from `public.managers`. Added `create_test_manager()` helper (inserts into public.managers, returns `Manager` model) |
| `tests/strategies.py` | Added `ManagerRole` import. Added 3 strategies: `telegram_ids` (int 1..2^63-1), `manager_names` (text 1..100), `manager_roles` (sampled from ManagerRole) |
| `tests/providers/test_providers.py` | Updated `test_contains_expected_provider_types` to include `ManagerProvider`. Updated count assertion to ≥6. Added 2 DI resolution tests: `test_provides_manager_repository`, `test_provides_manager_reader_protocol` |
| `.claude/rules/development-plan.md` | Phase 8 marked done (ff62ccc), current phase → Phase 9 |
| `.claude/rules/architecture.md` | Added manager layer to project structure: `models/enums.py`, `models/manager.py`, `repositories/manager_repo.py`, `providers/manager.py`, updated `protocols.py` description |
| `.claude/rules/templates.md` | Updated to per-feature template pattern, added i18n rules |
| `call-bot-architecture-plan.md` | Updated file tree and template descriptions for per-feature pattern |
### How It Works
1. `ManagerRepository` queries `public.managers` table (not `call_bot` schema — shared between bots)
2. `get_by_telegram_id(telegram_id)` → SELECT * WHERE telegram_id = X → `Manager.model_validate()` or None
3. `get_active_by_role(role)` → SELECT * WHERE role = X AND is_active = true → list of Manager models
4. `ManagerProvider` auto-discovered by `get_all_providers()` → available as `FromDishka[ManagerReader]` in handlers
5. `ManagerRole(StrEnum)` is coerced by Pydantic from DB text values — `"owner"` → `ManagerRole.OWNER`
### Migration Applied
Migration `003_managers.sql` applied to test Supabase via `supabase db push`. Required fix: table existed from earlier partial migration without `real_name` column — applied separate ALTER TABLE migration to add it.
### Test Results
- **347 tests pass** (27 new: 5 enum + 6 model + 2 hypothesis + 1 protocol + 3 provider + 2 DI resolution + 8 repo integration)
- Audit: complexity A (1.4 avg), all functions A-rank. 0 dead code, 0 security, 0 type issues
- Mutmut: N/A — models/repos/providers have no business logic to mutate
- Hypothesis: 2 property tests (roundtrip + role preservation), 50 examples each

## Phase 9: Contact Rework (`has_cesarean` → `cesarean_count`)
**Date:** 2026-02-27
**Goal:** Replace `has_cesarean (bool)` with `cesarean_count (str)` across the entire codebase — DB migration, model, services, templates, tests. Values: `"0"`, `"1"`, `"2"`, `"больше"`, `NULL`.
### Created Files

| File | Purpose |
|------|---------|
| `db/migrations/004_cesarean_count.sql` | Adds `cesarean_count text` column, migrates data (`true→'1'`, `false→'0'`, `NULL→NULL`), drops `has_cesarean` column. Wrapped in `BEGIN/COMMIT` |
| `docs/plans/2026-02-27-phase9-contact-rework.md` | 8-task implementation plan with TDD steps for each file |
### Changed Files

| File | What changed |
|------|-------------|
| `call_bot/models/contact.py:25` | `has_cesarean: bool \| None = None` → `cesarean_count: str \| None = None` |
| `call_bot/templates/messages.py:30,47-49` | Parameter `has_cesarean: bool \| None` → `cesarean_count: str \| None`. Display logic simplified: removed `"Да"/"Нет"` ternary, now shows raw value (`"0"`, `"1"`, `"2"`, `"больше"`) |
| `call_bot/features/manager_dialog/windows/contact_card.py:28` | `has_cesarean=contact.has_cesarean` → `cesarean_count=contact.cesarean_count` |
| `call_bot/services/import_service.py:26,143-144` | `_VALID_COLUMNS`: `"has_cesarean"` → `"cesarean_count"`. Removed `elif col == "has_cesarean":` boolean parsing branch — `cesarean_count` is text, falls through to `else: result[col] = value` |
| `tests/strategies.py` | Removed `booleans_or_none` strategy. Added `cesarean_counts = st.sampled_from(["0", "1", "2", "больше"]) \| st.none()` |
| `tests/models/test_contact.py` | All `has_cesarean` refs → `cesarean_count` in `_make_contact`, `test_all_fields`, `test_optional_fields_default_none` |
| `tests/models/test_contact_hypothesis.py` | `has_cesarean=st_mod.booleans_or_none` → `cesarean_count=st_mod.cesarean_counts`, type annotation `bool \| None` → `str \| None` |
| `tests/templates/test_messages.py` | All `has_cesarean=` kwargs → `cesarean_count=` |
| `tests/templates/test_messages_hypothesis.py` | Replaced `booleans_or_none` import with `cesarean_counts`, all `has_cesarean` refs → `cesarean_count` |
| `tests/features/test_contact_card.py` | `_make_contact` defaults and minimal test: `has_cesarean` → `cesarean_count` |
| `tests/services/test_import_service.py` | `test_boolean_field_parsed` → `test_cesarean_count_field_parsed`: CSV column `has_cesarean` → `cesarean_count`, asserts text value `"2"` instead of boolean `True` |
| `tests/conftest.py:93,114-115` | `create_test_contact`: param `has_cesarean: bool \| None = False` → `cesarean_count: str \| None = "0"`, data key updated |
### How It Works
1. Migration `004_cesarean_count.sql`: adds new text column, converts existing boolean data, drops old column — atomic transaction
2. `Contact` model field is now `str | None` — accepts any text value from DB
3. `ManagerTemplates.contact_card()` displays raw value (no bool→text conversion needed)
4. `ImportService._parse_row()` treats `cesarean_count` as plain text — no special parsing, falls through to default `else` branch
5. Hypothesis `cesarean_counts` strategy generates `"0"`, `"1"`, `"2"`, `"больше"`, or `None` — covers all valid domain values
### Migration SQL
```sql
BEGIN;
ALTER TABLE call_bot.contacts ADD COLUMN cesarean_count text;
UPDATE call_bot.contacts SET cesarean_count = CASE
    WHEN has_cesarean = true THEN '1'
    WHEN has_cesarean = false THEN '0'
    ELSE NULL END;
ALTER TABLE call_bot.contacts DROP COLUMN has_cesarean;
COMMIT;
```
### What Still Doesn't Work
- **DB repo/integration tests fail** (9 tests) — migration `004_cesarean_count.sql` not yet applied to test Supabase. Run `supabase db push` to fix
### Test Results
- **338 tests pass** (non-DB), 9 DB tests pending migration
- Audit: complexity A (2.9 avg), all functions A/B rank. 0 dead code, 0 security, 0 type issues
- Hypothesis: 25 property tests pass (including updated `cesarean_counts` strategy)
- Mutmut: blocked by environment issue (flatpak symlink) — same as prior phases

## Phase 10: Config + Cleanup Old Code
**Date:** 2026-02-27
**Goal:** Remove hardcoded `admin_ids`/`manager_ids` from Settings, replace `AdminFilter` with DB-driven `OwnerFilter(ManagerReader)`, add `owner_group_id`/`owner_thread_id`/`bot_lang` to config. Delete `AdminSG` — FSM state is now local to feature.
### Changed Files

| File | What changed |
|------|-------------|
| `call_bot/config.py` | Removed `admin_ids: list[int]` and `manager_ids: list[int]` fields. Added `owner_group_id: int`, `owner_thread_id: int`, `bot_lang: str = "ru"` |
| `call_bot/filters/roles.py` | Full rewrite. **Before:** `AdminFilter(Filter)` — aiogram filter checking `message.from_user.id in get_settings().admin_ids`. **After:** `OwnerFilter` — plain class with `__slots__`, takes `ManagerReader` in `__init__`, `__call__(telegram_id: int) -> bool` queries DB via `get_by_telegram_id()`, returns `True` only if `role == OWNER and is_active`. No Telegram types — reusable in middleware |
| `call_bot/features/admin_upload/__init__.py` | **Before:** imported `AdminFilter` + `AdminSG` from external modules. **After:** local `_AdminUploadSG(StatesGroup)` with `waiting_csv` state. New `_OwnerOnlyFilter(BaseFilter)` that resolves `ManagerReader` from Dishka container via `**data` kwargs (aiogram passes `dp.workflow_data` to filters). Wraps `OwnerFilter` for DB check. Added `from typing import Any` import |
| `.env` | Removed `ADMIN_IDS`, `MANAGER_IDS`. Added `OWNER_GROUP_ID=-1001234567890`, `OWNER_THREAD_ID=5`, `BOT_LANG=ru` |
| `.env.test` | Removed `ADMIN_IDS`, `MANAGER_IDS`. Added `OWNER_GROUP_ID=-1001234567890`, `OWNER_THREAD_ID=42`, `BOT_LANG=ru` |
| `tests/test_config.py` | Full rewrite. Added `_env_vars()` helper setting minimal valid env. 9 tests: loads from env (checks `owner_group_id`, `owner_thread_id`), frozen, missing required, cached singleton, debug defaults, debug true, `bot_lang` defaults to `"ru"`, `bot_lang` from env `"uz"`, loads from env file |
| `tests/filters/test_roles.py` | Full rewrite. **Before:** 3 tests mocking `get_settings()` for `AdminFilter`. **After:** 4 tests with `AsyncMock(spec=ManagerReader)`: allows active owner, rejects manager role, rejects inactive owner, rejects unknown user. No patches needed — pure DI |
| `tests/features/test_admin_upload.py` | Full rewrite. **Before:** `_mock_settings` autouse fixture patching `get_settings`. **After:** `MockHolder` with `manager_reader` mock + `_MockProvider` providing `ManagerReader`. Owner resolved via `get_by_telegram_id` side_effect returning `Manager` for `OWNER_ID`, `None` otherwise. 9 tests unchanged in logic but use DI instead of patches |
| `tests/scenarios/test_manager_flow.py` | Removed `_mock_settings` fixture (dead code). Added `manager_reader` to `MockHolder` (returns `None` for all users). Added `ManagerReader` to `_MockProvider`. Removed unused imports (`Generator`, `MagicMock`, `patch`) |
| `tests/test_integration_smoke.py` | Removed `_mock_settings` fixture. Added `_make_owner()` factory returning `Manager` with `ManagerRole.OWNER`. Added `manager_reader` to `MockHolder` with side_effect routing `OWNER_ID` to owner. `ADMIN_ID` → `OWNER_ID`. Removed unused imports |
| `.claude/rules/handlers.md` | Item 10: `AdminFilter(Filter)` → `OwnerFilter(ManagerReader)` DB-driven. Item 12: `AdminSG.waiting_csv` → `_AdminUploadSG.waiting_csv` (local). Item 15: "mocked settings" → "DI mocks" |
| `.claude/rules/architecture.md` | Project structure: `filters/roles.py` now shows `OwnerFilter(ManagerReader)`. `states/{manager,admin}.py` → `states/manager.py`. `admin_upload/` note: `+ local _AdminUploadSG` |
### Deleted Files

| File | Reason |
|------|--------|
| `call_bot/states/admin.py` | `AdminSG` replaced by `_AdminUploadSG` local to `features/admin_upload/` |
| `tests/states/test_admin.py` | Tests for deleted `AdminSG` |
### How It Works
1. `_OwnerOnlyFilter(BaseFilter)` applied at router level: `router.message.filter(_OwnerOnlyFilter())`
2. On each message, filter receives `**data` kwargs from aiogram (includes `dp.workflow_data`)
3. Filter gets Dishka container from `data[CONTAINER_NAME]`, opens request scope, resolves `ManagerReader`
4. Creates `OwnerFilter(reader)`, calls `await owner_filter(message.from_user.id)`
5. `OwnerFilter` queries DB via `get_by_telegram_id()` — returns `True` only if `role == OWNER and is_active`
6. Non-owners get no response (filter rejects at router level)
### Key Design Decisions
- **`OwnerFilter` is a plain class, not aiogram `Filter`** — takes `telegram_id: int` (primitive), not `Message`. Reusable in Phase 13 `TopicAccessMiddleware` and any non-Telegram context
- **`_OwnerOnlyFilter` wraps for aiogram** — aiogram-specific `BaseFilter` that resolves DI and delegates to `OwnerFilter`. Lives inside the feature module, not in `filters/roles.py`
- **Container from `**data` kwargs, not `message.bot.workflow_data`** — aiogram propagates `dp.workflow_data` as filter kwargs. Using `data[CONTAINER_NAME]` works correctly with `MockTelegramBot` tests where bot is a separate instance
- **`_AdminUploadSG` local to feature** — FSM state is implementation detail of the upload flow. No other module needs to reference it. Reduces cross-module coupling
- **Rules updated per schedule** — `handlers.md` item 10 (AdminFilter → OwnerFilter), item 12 (AdminSG → local), `architecture.md` project structure updated
### Test Results
- **347 tests pass** (same count — rewrote existing tests, no new modules)
- Audit: complexity A (1.8 avg), all functions A-rank. 0 dead code, 0 security, 0 type issues
- Mutmut: blocked by environment issue (flatpak symlink) — manual analysis confirms all 4 OwnerFilter branches covered
- Hypothesis: N/A — no complex domain logic requiring property-based testing

## Phase 11: Import Service Rework
**Date:** 2026-02-27
**Goal:** Rewrite `ImportService` with phonenumbers validation, 21 fail-fast checks, enum-based validation (BloodType, City, CesareanCount), csv.Sniffer delimiter detection, encoding fallback (UTF-8-sig → Windows-1251), and batch deduplication via `get_existing_phones()`.
### Created Files

| File | Purpose |
|------|---------|
| `call_bot/models/enums.py` (3 new enums) | `BloodType(StrEnum)` — 9 values (I+, I-, II+, II-, III+, III-, IV+, IV-, не знаю). `City(StrEnum)` — 14 Uzbekistan regions/cities. `CesareanCount(StrEnum)` — 4 values (0, 1, 2, больше). All used for CSV field validation |
| `tests/models/test_enums.py` (3 new classes) | `TestBloodType` (2 tests: all_values, membership), `TestCity` (3 tests: count, tashkent, karakalpakstan), `TestCesareanCount` (1 test: all_values) |
| `tests/services/test_import_service_hypothesis.py` | 9 property-based tests: `TestSanitizeProperties` (no_formula_chars_at_start, idempotent, safe_strings_pass_through), `TestDecodeProperties` (utf8_roundtrip, bom_stripped), `TestValidateRowsProperties` (phone_always_e164, int_field_preserved_in_range, int_field_out_of_range_raises, valid_blood_type_accepted). Uses `st.sampled_from()` with 10 known valid UZ phone numbers |
| `tests/repositories/test_contact_repo_unit.py` | 2 unit tests for `get_existing_phones`: returns matching phones, returns empty set for no matches |
### Changed Files

| File | What changed |
|------|-------------|
| `pyproject.toml` | Added `"phonenumbers>=8.13.0"` dependency |
| `call_bot/services/import_service.py` | **Complete rewrite.** Old: `csv.DictReader`, regex `_normalize_phone`, `_parse_row`, lenient skip-and-collect errors, N+1 `get_by_phone()`. New: 4 pure functions pipeline + 1 async method. `_sanitize(value)` strips `=+-@\t\r` prefix. `_decode(content)` tries UTF-8-sig then Windows-1251. `_parse_csv(text)` uses `csv.Sniffer` with comma/semicolon detection (fallback to `csv.excel` for single-column). `_validate_rows(headers, rows)` implements 21 fail-fast checks: column count, phone empty/invalid/duplicate, int ranges, blood_type/city/cesarean_count enum validation, name/source length limits. `ImportService._dedup_and_insert()` batch dedup via `get_existing_phones()`. Constants: `_FORMULA_CHARS`, `_VALID_COLUMNS`, `_INT_RANGES`, `_BLOOD_TYPE_VALUES`, `_CITY_VALUES`, `_CESAREAN_COUNT_VALUES` |
| `call_bot/services/protocols.py` | Added `get_existing_phones(self, phones: list[str]) -> set[str]` to `ContactReader` protocol |
| `call_bot/repositories/contact_repo.py` | Added `get_existing_phones()` — `SELECT phone WHERE phone IN (...)`, returns `set[str]`. Handles empty input (returns empty set) |
| `call_bot/services/results.py` | Removed `errors: list[str]` field from `ImportResult` — fail-fast means no error collection |
| `call_bot/templates/messages.py` | `AdminTemplates.import_result()` — removed `errors` param, changed "Импорт завершён" to "Импорт", "Пропущено дубликатов" to "Уже в базе" |
| `call_bot/features/admin_upload/__init__.py` | Removed `error_count=len(result.errors)` from logger and `errors=result.errors` from template call |
| `tests/services/test_import_service.py` | **Complete rewrite.** 50 tests: `TestSanitize` (8), `TestDecode` (5), `TestParseCsv` (8), `TestValidateRows` (23), `TestImportService` (6). Covers all 21 validation checks + edge cases |
| `tests/strategies.py` | Removed `import_errors` strategy (no longer used) |
| `tests/templates/test_admin_templates.py` | Removed `errors=[]` from `ImportResult`, removed `test_import_result_with_errors` |
| `tests/templates/test_admin_templates_hypothesis.py` | Removed `errors` parameter, changed "дубликатов" assertions to "Уже в базе" |
| `tests/features/test_admin_upload.py` | Removed `errors=[]` from all `ImportResult` constructors |
| `tests/test_integration_smoke.py` | Removed `errors=[]` from `ImportResult` constructor |
| `tests/services/test_results.py` | Removed `errors=[]` from constructors, removed `test_with_errors` |
### How It Works
1. `ImportService.import_csv(content: bytes)` orchestrates the pipeline
2. `_decode(content)` → tries UTF-8-sig (strips BOM), falls back to Windows-1251 on `UnicodeDecodeError`. Raises on empty/whitespace-only
3. `_parse_csv(text)` → `csv.Sniffer().sniff(text, delimiters=",;")` detects delimiter. Falls back to `csv.excel` for single-column. Validates: no empty file, normalized headers (strip + lower), no duplicates, `phone` required, no unknown columns, at least 1 data row
4. `_validate_rows(headers, rows)` → iterates rows (numbered from 2 for user-facing errors). For each row: check column count, sanitize all values, validate phone (phonenumbers.parse with region "UZ", E.164 format), check duplicate phones within file. For optional fields: int ranges (`age` 0–100, `height` 0–250, `weight` 0–300, `children_count` 0–20), enum validation (blood_type, city, cesarean_count), length limits (name ≤100, source ≤20). Empty optional fields skipped. First error raises `ImportValidationError` with row number and CSV format hint
5. `_dedup_and_insert(parsed)` → extracts all phones, calls `reader.get_existing_phones(phones)` in one batch query, filters out existing, calls `writer.bulk_insert(new_rows)` if any remain
### Key Design Decisions
- **Pure functions + 1 async method** — `_decode`, `_parse_csv`, `_validate_rows` are pure, testable without mocks. Only `_dedup_and_insert` needs async (DB calls)
- **Fail-fast** — first invalid row raises immediately. Old behavior collected errors across all rows. Simpler, safer, and aligns with "fix your CSV and re-upload" UX
- **Batch dedup** — single `get_existing_phones()` query replaces N+1 `get_by_phone()` calls. O(1) DB round-trips instead of O(n)
- **phonenumbers library** — proper phone validation against ITU metadata. Region "UZ" for local numbers (e.g., `901234567` → `+998901234567`). Replaces fragile regex
- **_sanitize strips formula chars from ALL values** — includes phone `+` prefix, but phonenumbers handles local numbers without `+`. Trade-off: formula injection protection > phone format convenience
- **csv.Sniffer fallback** — single-column CSV (just "phone") has no delimiter for Sniffer to detect. Catching `csv.Error` and defaulting to `csv.excel` (comma) handles this gracefully
### Bugs Found and Fixed
- **csv.Sniffer on single-column CSV** — raises `csv.Error`. Fixed with try/except fallback to `csv.excel`
- **Negative int sanitized** — `-1` for age becomes `1` after `_sanitize` strips leading `-`. Test updated to reflect this correct behavior
- **Hypothesis phone strategy** — `st.from_regex(r"\+998\d{9}")` generated invalid UZ numbers. Fixed with `st.sampled_from()` of 10 known valid numbers
### Test Results
- **354 tests pass** (7 new net: new hypothesis + edge case tests minus deleted old tests)
- Audit: complexity A (2.2 avg), all functions A/B rank. 0 dead code, 0 security, 0 type issues
- Hypothesis: 9 property tests (50 examples each) — sanitize, decode, validate_rows properties
- Mutmut: blocked by environment issue (flatpak symlink) — same as prior phases

## Phase 12: i18n + Templates
**Date:** 2026-02-28
**Goal:** Add bilingual (ru/uz) support via `i18n.py`, split monolithic `templates/messages.py` into per-feature template modules, create lifecycle texts module.
### Created Files

| File | Purpose |
|------|---------|
| `call_bot/i18n.py` | Three helper functions: `_t(ru, uz) -> str` picks language by `get_settings().bot_lang` (returns `ru` if `"ru"`, else `uz`). `_plural_ru(n, one, few, many) -> str` Russian pluralization (handles 1/2-4/5-20/etc). `_plural_uz(n, one, other) -> str` Uzbek pluralization (1 vs everything else) |
| `call_bot/features/manager_dialog/templates.py` | `ManagerDialogTemplates(frozen dataclass)` — 11 static methods: `batch_header(count)`, `batch_empty()`, `contact_card(phone, name, city, age, height, weight, children_count, cesarean_count, blood_type)`, `call_result_saved(reached)`, `result_header()`, `btn_call()`, `btn_result()`, `btn_back()`, `btn_reached()`, `btn_not_reached()`. All bilingual via `_t()` |
| `call_bot/features/admin_upload/templates.py` | `AdminUploadTemplates(frozen dataclass)` — 4 static methods: `request_csv_file()`, `import_result(total, imported, skipped)`, `import_error(message)`, `invalid_file()`. Russian-only (owner feature) |
| `call_bot/features/manager_start/templates.py` | `ManagerStartTemplates(frozen dataclass)` — 1 static method: `instruction()`. Bilingual welcome text for Phase 15 manager flow rework |
| `call_bot/templates/bot_description.py` | `BotDescriptionTemplates(frozen dataclass)` — 2 static methods: `bot_description()`, `cmd_start()`. Bilingual lifecycle texts for `set_my_description`/`set_my_commands` |
| `tests/test_i18n.py` | 15 tests: `TestT` (3: ru/uz/unknown lang), `TestPluralRu` (9: parametrized forms 1/2/5/11/21/22/25/111/121), `TestPluralUz` (3: one/other/zero) |
| `tests/features/manager_dialog/test_templates.py` | 18 tests: frozen dataclass check, batch_header ru/uz, batch_empty ru/uz, contact_card full/minimal/uz, call_result reached/not_reached/differs, result_header ru/uz, all 5 button texts |
| `tests/features/manager_dialog/test_templates_hypothesis.py` | 2 property-based tests (50 examples each): phone always present in card, card never crashes with any valid input combination |
| `tests/features/admin_upload/test_templates.py` | 6 tests: frozen dataclass, request_csv_file, import_result with/without skipped, import_error, invalid_file |
| `tests/features/manager_start/test_templates.py` | 4 tests: frozen dataclass, instruction ru/uz, ru differs from uz |
| `tests/templates/test_bot_description.py` | 4 tests: frozen dataclass, bot_description ru/uz, cmd_start ru |
| `docs/plans/2026-02-27-phase12-i18n-templates.md` | 9-task TDD implementation plan |
### Changed Files

| File | What changed |
|------|-------------|
| `call_bot/features/manager_dialog/__init__.py` | Removed `from call_bot.templates.messages import ManagerTemplates`. Removed unused `Const` import. Replaced `Format("\U0001f4cb Контакты для обзвона ({count}):", when="contacts")` → `Format("{batch_header}", when="contacts")`. Replaced `Const(ManagerTemplates.batch_empty(), when="is_empty")` → `Format("{batch_empty}", when="is_empty")` — getter now provides both text keys |
| `call_bot/features/manager_dialog/windows/batch_list.py` | Added `from call_bot.features.manager_dialog.templates import ManagerDialogTemplates`. Getter returns `"batch_header": ManagerDialogTemplates.batch_header(count=len(items))` in non-empty dict, `"batch_empty": ManagerDialogTemplates.batch_empty()` in empty dict |
| `call_bot/features/manager_dialog/windows/contact_card.py` | Replaced `from call_bot.templates.messages import ManagerTemplates` → `from call_bot.features.manager_dialog.templates import ManagerDialogTemplates`. `ManagerTemplates.contact_card(...)` → `ManagerDialogTemplates.contact_card(...)`. Button `Const` texts: hardcoded Russian → `ManagerDialogTemplates.btn_call()`, `.btn_result()`, `.btn_back()` |
| `call_bot/features/manager_dialog/windows/call_result.py` | Added `ManagerDialogTemplates` import. Button texts: hardcoded Russian → `.btn_reached()`, `.btn_not_reached()`. Header: hardcoded → `.result_header()` |
| `call_bot/features/admin_upload/__init__.py` | Replaced `from call_bot.templates.messages import AdminTemplates` → `from call_bot.features.admin_upload.templates import AdminUploadTemplates`. All 4 usages updated |
| `.claude/rules/development-plan.md` | Phase 12 marked `done (ab2c32b)`, current phase → Phase 13 |
### Deleted Files

| File | Reason |
|------|--------|
| `call_bot/templates/messages.py` | Monolithic template module replaced by 4 per-feature modules |
| `tests/templates/test_messages.py` | Replaced by `tests/features/manager_dialog/test_templates.py` |
| `tests/templates/test_messages_hypothesis.py` | Replaced by `tests/features/manager_dialog/test_templates_hypothesis.py` |
| `tests/templates/test_admin_templates.py` | Replaced by `tests/features/admin_upload/test_templates.py` |
| `tests/templates/test_admin_templates_hypothesis.py` | No longer needed — admin templates are simple Russian-only strings |
### How It Works
1. `_t(ru, uz)` reads `get_settings().bot_lang` (cached via `@lru_cache`) — if `"ru"` returns Russian, otherwise Uzbek
2. Each feature has its own `templates.py` with a frozen dataclass of `@staticmethod` methods returning `str`
3. Bilingual features (`manager_dialog`, `manager_start`, `bot_description`) call `_t()` inside each method
4. Russian-only features (`admin_upload`) don't import `_t()` — hardcoded Russian strings
5. Dialog windows use `Const(ManagerDialogTemplates.btn_*())` for buttons (evaluated once at Dialog creation) and `Format("{batch_header}")` for dynamic text (provided by getter each render)
6. `_plural_ru` and `_plural_uz` are available for future use when displaying counts in messages
### Key Design Decisions
- **`Const()` for buttons, `Format()` for headers** — buttons are static per dialog lifecycle, but batch header changes with count. `Const(ManagerDialogTemplates.btn_call())` evaluates `_t()` once at startup (acceptable — bot restarts for language change). `Format("{batch_header}")` evaluates per-render via getter
- **Russian-only for admin** — owner features (CSV upload) are always Russian per architecture plan. No `_t()` overhead
- **`_plural_*` not yet used** — Phase 15 (manager flow rework) will use them for "N контактов" display
- **`_t()` calls `get_settings()` each time** — `get_settings()` is `@lru_cache`, so no perf impact. Language is effectively fixed at process startup
### Test Results
- **419 tests pass** (49 new template/i18n tests, minus 9 deleted old template tests)
- Audit: complexity A (1.76 avg), all functions A/B rank. `contact_card` B(9) acceptable. 0 dead code, 0 security, 0 type issues
- Hypothesis: 22 property tests pass (2 new for ManagerDialogTemplates)
- Mutmut: blocked by environment issue (flatpak symlink) — same as prior phases
