# Progress
*(Phases 1, 1.5, 2, 3 archived — see git history for details)*

## Phase 3: Services
**Date:** 2026-02-26
**Goal:** Create three services (BatchService, CallResultService, ImportService) — the business logic layer between handlers/dialogs and repositories. Services depend on protocol interfaces, not concrete repos.
### Created Files

| File | Purpose |
|------|---------|
| `call_bot/services/results.py` | Two frozen dataclasses: `ImportResult(total, imported, skipped, errors: list[str])` and `CallResult(contact_id, status)`. Both `@dataclass(frozen=True, slots=True)` — immutable value objects returned by services |
| `call_bot/services/batch_service.py` | `BatchService` with `__slots__`, takes `ContactReader` via DI. Single method `get_batch() -> list[Contact]` — calls `reader.get_batch(BATCH_SIZE)`, raises `BatchExhaustedError` if empty, logs via structlog |
| `call_bot/services/call_result_service.py` | `CallResultService` with `__slots__`, takes `ContactWriter` via DI. Single method `record(contact_id, reached: bool) -> CallResult` — maps `reached` to status (`"called"` / `"not_reached"`), calls `writer.update()`, returns `CallResult`. Propagates `ContactNotFoundError` |
| `call_bot/services/import_service.py` | `ImportService` with `__slots__`, takes `ContactReader` + `ContactWriter`. Method `import_csv(content: bytes) -> ImportResult` — decodes UTF-8-sig, validates phone column, deduplicates within file (set) and against DB (`get_by_phone`), sanitizes formula injection (`=+-@\t\r`), normalizes phone (strips whitespace), parses int fields (`age`, `height`, `weight`, `children_count`), parses bool (`has_cesarean`), bulk-inserts via `writer.bulk_insert()`. Helper functions: `_normalize_phone()`, `_sanitize()`, `_parse_row()` |
| `db/migrations/002_add_status.sql` | Adds `status text NOT NULL DEFAULT 'new'` column to `call_bot.contacts` |
| `docs/plans/2026-02-26-phase3-services.md` | TDD implementation plan: 7 tasks with exact code, test steps, verification commands |
| `tests/services/__init__.py` | Empty package init |
| `tests/services/test_results.py` | 5 tests: creation, frozen immutability for both `ImportResult` and `CallResult` |
| `tests/services/test_batch_service.py` | 3 tests: returns contacts, raises `BatchExhaustedError` on empty, uses `BATCH_SIZE` constant |
| `tests/services/test_call_result_service.py` | 3 tests: record reached, record not reached, propagates `ContactNotFoundError` |
| `tests/services/test_import_service.py` | 12 tests: minimal CSV, optional fields, DB duplicates, within-file duplicates, missing phone column, empty CSV, formula injection stripping, phone normalization, empty phone row, integer parsing, boolean parsing, non-numeric int field skipped |
| `tests/services/test_import_service_hypothesis.py` | 6 property-based tests: `_normalize_phone` (idempotence, no whitespace, strips any whitespace), `_sanitize` (no formula chars at start, idempotence, safe strings pass through) |
### Changed Files

| File | What changed |
|------|-------------|
| `call_bot/models/contact.py` | Added `status: str = "new"` field after `source` — tracks contact call status |
| `call_bot/repositories/contact_repo.py` | `get_batch()` now filters `.eq("status", "new")` — only returns unprocessed contacts |
| `tests/repositories/test_contact_repo.py` | Added `test_get_batch_skips_called_contacts` — creates 2 contacts, marks one as `"called"`, verifies it's excluded from batch |
| `tests/strategies.py` | Added `statuses = st.sampled_from(["new", "called", "not_reached"])` strategy |
### How It Works
1. Manager requests batch → `BatchService.get_batch()` → `ContactReader.get_batch(10)` returns up to 10 contacts with `status='new'`
2. Manager calls contact → `CallResultService.record(contact_id=42, reached=True)` → `ContactWriter.update(42, {"status": "called"})` → returns `CallResult`
3. Admin uploads CSV → `ImportService.import_csv(bytes)` → parses CSV, normalizes phones, checks for duplicates (within file + DB), sanitizes formula injection, parses typed fields, bulk-inserts new contacts → returns `ImportResult(total, imported, skipped, errors)`
### Bugs Found and Fixed
- **Non-numeric int field crash** (found in audit): `int(value)` in `_parse_row` would raise `ValueError` on non-numeric data in integer columns (e.g., `age=abc`). Fixed with `try/except ValueError: continue` — silently skips unparseable integer fields instead of crashing the entire import
### Test Results
- **179 tests pass** (29 new: 5 results + 3 batch + 3 call_result + 12 import + 6 hypothesis)
- Audit: complexity A (2.4 avg), highest B(9) for `import_csv` — acceptable for CSV parsing. 0 dead code, 0 security, 0 type issues
- Mutmut: blocked by environment issue (flatpak symlink in .venv) — same as Phase 1

## Phase 4: DI + Middleware
**Date:** 2026-02-26
**Goal:** Wire up Dishka dependency injection (InfraProvider + ServiceProvider) and create middleware (TelegramErrorMiddleware, LoggingContextMiddleware) + structlog configuration.
### Created Files

| File | Purpose |
|------|---------|
| `call_bot/logging_config.py` | `setup_logging(*, json_logs: bool)` — configures structlog with `merge_contextvars` as first processor, `add_log_level`, `TimeStamper(fmt="iso")`, `StackInfoRenderer()`, `ExceptionRenderer()`, then `JSONRenderer` (prod) or `ConsoleRenderer` (dev). Suppresses noisy loggers (`httpx`, `aiogram.event`, `hpack`) to WARNING. Uses `PrintLoggerFactory(file=sys.stderr)` and `make_filtering_bound_logger(INFO)` |
| `call_bot/providers/__init__.py` | Empty package init |
| `call_bot/providers/infra_provider.py` | `InfraProvider(Provider)` — APP scope. Two providers: `get_settings() -> Settings` (returns `get_settings()` singleton), `get_supabase(settings) -> AsyncIterable[AsyncClient]` (creates via `acreate_client()`, yields for container lifetime) |
| `call_bot/providers/service_provider.py` | `ServiceProvider(Provider)` — REQUEST scope. `get_contact_repo(client) -> AnyOf[ContactRepository, ContactReader, ContactWriter]` exposes single repo instance as all three types. Declarative `provide()` for `BatchService`, `CallResultService`, `ImportService` — Dishka auto-resolves constructor dependencies |
| `call_bot/middlewares/__init__.py` | Empty package init |
| `call_bot/middlewares/error_handler.py` | `TelegramErrorMiddleware(BaseMiddleware)` — for `dp.update.outer_middleware`. Handles: `TelegramRetryAfter` (sleep + 1 retry, re-raise on second), `TelegramBadRequest "message is not modified"` (swallow), `TelegramForbiddenError` (log warning + swallow). All other exceptions propagate |
| `call_bot/middlewares/logging_context.py` | `LoggingContextMiddleware(BaseMiddleware)` — for `dp.update.outer_middleware`. Clears contextvars, extracts `user_id` from `data["event_from_user"]` and `update_type` from `event.event_type`, binds to structlog, clears in `finally`. No PII — only `user_id` (int) |
| `tests/providers/__init__.py` | Empty package init |
| `tests/providers/test_infra_provider.py` | 3 integration tests: provides Settings, provides AsyncClient, Settings is singleton. Uses real test Supabase |
| `tests/providers/test_service_provider.py` | 6 tests: resolves ContactRepository, ContactReader (same instance), ContactWriter (same instance), BatchService, CallResultService, ImportService. Uses `container()` context manager for REQUEST scope |
| `tests/middlewares/__init__.py` | Empty package init |
| `tests/middlewares/test_error_handler.py` | 7 tests in 4 classes: retry after sleep (1 retry), re-raise on second retry, swallow "not modified", re-raise other bad requests, swallow forbidden, pass-through success, propagate non-Telegram errors |
| `tests/middlewares/test_logging_context.py` | 5 tests: binds user_id, binds context during handler (captured via `get_contextvars()`), clears after handler, clears on error, handles missing user (channel posts) |
| `tests/test_logging_config.py` | 14 tests: JSON/console renderer selection, mutual exclusion, merge_contextvars first, all processors present, noisy loggers suppressed, cache enabled, stderr factory, wrapper class, renderer last |
### How It Works
1. At startup: `setup_logging(json_logs=...)` configures structlog processors globally. `merge_contextvars` first ensures all logs include request context
2. `InfraProvider` (APP scope) creates `Settings` and `AsyncClient` once — shared across all requests
3. `ServiceProvider` (REQUEST scope) creates `ContactRepository` per-request via `AnyOf` — exposed as `ContactReader` + `ContactWriter`. Services auto-resolved by Dishka from constructor type hints
4. Middleware order: `TelegramErrorMiddleware` (outer) → `LoggingContextMiddleware` (outer) → handler. Error middleware catches Telegram API errors globally. Logging middleware binds `user_id`+`update_type` to structlog context for all downstream logs
5. `ChatActionMiddleware` — uses aiogram's built-in, will be registered in Phase 7 (main.py)
### Bugs Found and Fixed
- **`add_logger_name` incompatible with `PrintLoggerFactory`**: `structlog.stdlib.add_logger_name` processor accesses `logger.name` which doesn't exist on `PrintLogger`. Removed from processor chain — logger names are not needed when using structlog's native loggers directly
### Test Results
- **215 tests pass** (35 new: 14 logging + 3 infra provider + 6 service provider + 7 error middleware + 5 logging middleware)
- Audit: complexity A (3.0 avg), highest B(6) for `TelegramErrorMiddleware.__call__` — acceptable for error handling. 0 dead code, 0 security, 0 type issues
- Mutmut: blocked by environment issue (flatpak symlink) — same as Phase 1/3

## Phase 5: Manager Dialogs
**Date:** 2026-02-26
**Goal:** Implement the three-window aiogram-dialog flow (batch list → contact card → call result) with states, templates, DI-injected getters/handlers, and /start command.
### Created Files

| File | Purpose |
|------|---------|
| `call_bot/states/__init__.py` | Empty package init |
| `call_bot/states/manager.py` | `ManagerSG(StatesGroup)` — 3 states: `batch_list`, `contact_card`, `call_result`. FSM for the manager dialog flow |
| `call_bot/templates/__init__.py` | Empty package init |
| `call_bot/templates/messages.py` | `ManagerTemplates` frozen dataclass with `@staticmethod` methods: `batch_header(count)`, `batch_empty()`, `contact_card(phone, name, city, age, height, weight, children_count, has_cesarean, blood_type)`, `call_result_saved(reached)`. Module constant `_HEADER` for card title. None fields omitted from output |
| `call_bot/dialogs/__init__.py` | Empty package init |
| `call_bot/dialogs/manager/__init__.py` | `manager_dialog = Dialog(...)` — assembles 3 Windows with getters, widgets, states. Uses `Format(when="contacts")` + `Const(ManagerTemplates.batch_empty(), when="is_empty")` for conditional display |
| `call_bot/dialogs/manager/windows/__init__.py` | Empty package init |
| `call_bot/dialogs/manager/windows/batch_list.py` | `batch_list_getter_impl(batch_service)` — pure logic: calls `get_batch()`, catches `BatchExhaustedError` → returns empty state, maps contacts to `{id, display}` dicts. `batch_list_getter` — `@inject` DI wrapper. `on_contact_selected` — stores `int(item_id)` in `dialog_data["contact_id"]`, switches to contact_card. `batch_list_select: Select` — widget with display format |
| `call_bot/dialogs/manager/windows/contact_card.py` | `contact_card_getter_impl(contact_id, reader)` — pure logic: calls `reader.get_by_id()`, builds `card_text` via `ManagerTemplates.contact_card()`, returns dict for widgets. `contact_card_getter` — `@inject` DI wrapper. Widget constants: `CALL_BUTTON` (Url tel:), `RESULT_BUTTON` (SwitchTo call_result), `BACK_BUTTON` (SwitchTo batch_list) |
| `call_bot/dialogs/manager/windows/call_result.py` | `on_reached_impl`/`on_not_reached_impl` — pure logic: call `call_result_service.record()` + switch to batch_list. `on_reached`/`on_not_reached` — `@inject` DI wrappers. Widget constants: `REACHED_BUTTON`, `NOT_REACHED_BUTTON`, `RESULT_HEADER` |
| `call_bot/handlers/__init__.py` | Empty package init |
| `call_bot/handlers/manager/__init__.py` | Empty package init |
| `call_bot/handlers/manager/start.py` | `manager_router = Router(name="manager")`. `cmd_start` — `/start` handler, launches `dialog_manager.start(ManagerSG.batch_list, mode=StartMode.RESET_STACK)` |
| `docs/plans/2026-02-26-phase5-manager-dialogs.md` | TDD implementation plan: 8 tasks with exact code, test steps, verification commands |
| `tests/states/test_manager.py` | 5 tests: is StatesGroup, has 3 states, exactly 3 states |
| `tests/templates/test_messages.py` | 10 tests: frozen dataclass, batch_header/empty, contact_card (full/minimal/omits-none), call_result_saved (reached/not/differs) |
| `tests/templates/test_messages_hypothesis.py` | 3 property-based tests: phone always in card, card never crashes, label iff field not None |
| `tests/dialogs/test_batch_list.py` | 6 tests: returns contacts, phone fallback (None/empty), single batch, batch exhausted, stores id and switches |
| `tests/dialogs/test_contact_card.py` | 5 tests: returns fields, card text (full/minimal), propagates not found, name fallback |
| `tests/dialogs/test_call_result.py` | 4 tests: reached records+switches, not reached records+switches, propagates not found (2) |
| `tests/dialogs/test_manager_dialog.py` | 3 tests: is Dialog, has 3 windows, correct states |
| `tests/handlers/test_start.py` | 2 integration tests: /start sends batch list, /start shows empty when no contacts. Uses `MockTelegramBot` + `_MockProvider(Provider)` + `MockHolder` pattern |
### Changed Files

| File | What changed |
|------|-------------|
| `pyproject.toml` | Added `ignore = ["RUF001"]` — suppresses false positives for Cyrillic characters in Russian UI texts |
| `tests/conftest.py` | Import reordering by ruff (supabase after call_bot) |
| `tests/repositories/conftest.py` | Import reordering by ruff |
| `tests/test_db_smoke.py` | Import reordering by ruff |
### How It Works
1. User sends `/start` → `cmd_start` handler launches `dialog_manager.start(ManagerSG.batch_list)`
2. Batch list window: `batch_list_getter` (via Dishka DI) calls `BatchService.get_batch()`, returns contacts as `{id, display}` dicts for `Select` widget. On exhaustion → shows "Все контакты обработаны!" text
3. User taps contact → `on_contact_selected` stores `contact_id` in `dialog_data`, switches to `ManagerSG.contact_card`
4. Contact card window: `contact_card_getter` loads contact via `ContactReader.get_by_id()`, builds `card_text` via `ManagerTemplates.contact_card()`. Shows phone link (tel: URL), "Результат" and "К списку" buttons
5. User taps "Результат" → switches to `ManagerSG.call_result` showing "Дозвонилась"/"Не дозвонилась" buttons
6. User taps result → `on_reached_impl`/`on_not_reached_impl` calls `CallResultService.record()`, switches back to batch_list
### Key Design Decision: impl/wrapper Split
Dishka's `@inject` decorator requires `dishka_container` in kwargs — direct calls in tests fail with `KeyError`. Solution: split every getter/handler into `*_impl` (pure testable logic) + `@inject` wrapper (DI wiring). Tests import `*_impl` functions.
### Test Results
- **253 tests pass** (38 new: 5 states + 10 templates + 3 hypothesis + 6 batch_list + 5 contact_card + 4 call_result + 3 dialog + 2 handlers)
- Audit: complexity A (2.0 avg), highest B(10) for `contact_card` template — acceptable for 8-field formatting. 0 security, 0 type issues
- Dead code found + fixed: removed 2 unused widget constants (`BATCH_LIST_EMPTY_TEXT`, `BATCH_LIST_HEADER`) and used `ManagerTemplates.batch_empty()` in dialog assembly instead of hardcoded string
- Mutmut: blocked by environment issue (flatpak symlink) — same as Phase 1/3/4

## Phase 6: Admin Handlers
**Date:** 2026-02-26
**Goal:** Implement admin CSV upload flow — `/upload` command, AdminFilter for role-based access, FSM two-step flow (command → file), router-level error handler for ImportValidationError.
### Created Files

| File | Purpose |
|------|---------|
| `call_bot/filters/__init__.py` | Empty package init |
| `call_bot/filters/roles.py` | `AdminFilter(Filter)` — checks `message.from_user.id in get_settings().admin_ids`. Applied at router level via `admin_router.message.filter(AdminFilter())` |
| `call_bot/handlers/admin/__init__.py` | Empty package init |
| `call_bot/handlers/admin/upload.py` | `admin_router = Router(name="admin")` with AdminFilter at router level. 4 handlers: `cmd_upload` (sets `AdminSG.waiting_csv`, replies with prompt), `handle_csv_upload` (FSM waiting_csv + F.document filter, validates `.csv` extension, downloads via `bot.download()`, calls `import_service.import_csv(bytes)`, clears state, replies with result), `handle_non_document_in_upload` (FSM waiting_csv catch-all, reminds to send CSV), `admin_error_handler` (`@admin_router.errors()`, catches `ImportValidationError` → user-friendly message) |
| `call_bot/states/admin.py` | `AdminSG(StatesGroup)` — single state `waiting_csv` for the upload FSM flow |
| `docs/plans/2026-02-26-phase6-admin-handlers.md` | TDD implementation plan: 4 tasks with exact code, test steps, verification commands |
| `tests/filters/__init__.py` | Empty package init |
| `tests/filters/test_roles.py` | 3 unit tests: allows admin, rejects non-admin, rejects no user. Uses `patch("call_bot.filters.roles.get_settings")` for isolation from `.env.test` |
| `tests/handlers/test_admin_upload.py` | 9 integration tests: `/upload` asks for CSV, non-admin ignored, CSV success (shows result), calls service with bytes, validation error shown, non-document reminder, non-csv rejected, state cleared after success, document without filename rejected. Uses `MockTelegramBot` + `MockHolder` + `_MockProvider` pattern |
| `tests/states/test_admin.py` | 3 unit tests: is StatesGroup, has waiting_csv, exactly 1 state |
| `tests/templates/test_admin_templates.py` | 7 unit tests: frozen dataclass, request_csv_file, import_result (all/skipped/errors), import_error, invalid_file |
| `tests/templates/test_admin_templates_hypothesis.py` | 5 property-based tests: never crashes, contains imported count, skipped shown iff nonzero, errors shown iff nonempty, error message preserved |
### Changed Files

| File | What changed |
|------|-------------|
| `call_bot/templates/messages.py` | Added `AdminTemplates` frozen dataclass with 4 `@staticmethod` methods: `request_csv_file()` (prompt with required column), `import_result(total, imported, skipped, errors)` (conditional lines for skipped/errors), `import_error(message)` (error wrapper), `invalid_file()` (non-csv rejection) |
| `call-bot-architecture-plan.md` | Added feature #12 `/cancel в upload flow` to "Фичи на будущее" table |
| `tests/strategies.py` | Added `totals` (int 0-10000) and `import_errors` (list of strings) strategies for hypothesis tests |
### How It Works
1. Admin sends `/upload` → `cmd_upload` sets FSM state `AdminSG.waiting_csv`, replies "Отправьте CSV файл с контактами"
2. Admin sends `.csv` document → `handle_csv_upload` validates extension, downloads bytes via `message.bot.download()`, calls `import_service.import_csv(content)`, clears FSM state, replies with import result
3. Admin sends non-csv document → `handle_csv_upload` rejects with "Отправьте файл в формате .csv", stays in waiting state
4. Admin sends text while waiting → `handle_non_document_in_upload` reminds to send CSV file
5. `ImportValidationError` (e.g. missing phone column) → `admin_error_handler` catches at router level, replies with "Ошибка импорта: ..."
6. Non-admin sends `/upload` → `AdminFilter` blocks at router level, no response
### Key Design Decisions
- **AdminFilter uses `get_settings()` directly** — not through DI. Filter is self-contained, testable via `patch()`. Avoids DI complexity in filter layer
- **Tests mock `get_settings`** — independent of `.env.test` admin_ids. Default MockTelegramBot user_id=123456789 is set as admin in test fixture
- **`assert` for mypy narrowing** — `message.document`, `message.bot`, download result are asserted not-None. Guaranteed by aiogram filters but mypy doesn't know. Using `assert` over `if` to keep handler thin
- **`/cancel` deferred** — added to architecture plan feature #12. Current flow: admin can just send `/upload` again to restart
### Test Results
- **280 tests pass** (27 new: 3 filter + 3 states + 7 templates + 5 hypothesis + 9 handlers)
- Audit: complexity A (2.5 avg), highest B(6) for `handle_csv_upload` — acceptable for file handling flow. 0 dead code, 0 security, 0 type issues
- Mutmut: blocked by environment issue (flatpak symlink) — same as Phase 1/3/4/5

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
