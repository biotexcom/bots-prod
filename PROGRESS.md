# Progress

## Phase 1: Infrastructure
**Date:** 2026-02-26
**Goal:** Create foundational infrastructure — config, exceptions, constants, SQL migration, test setup. First code in the project.
### Created Files

| File | Purpose |
|------|---------|
| `.env.example` | Template with 5 env vars: `BOT_TOKEN`, `SUPABASE_URL`, `SUPABASE_KEY`, `ADMIN_IDS` (JSON list), `MANAGER_IDS` (JSON list) |
| `call_bot/__init__.py` | Empty package init for main `call_bot` package |
| `call_bot/common/__init__.py` | Empty package init for `common` subpackage |
| `call_bot/common/constants.py` | `BATCH_SIZE: Final[int] = 10` — number of contacts per manager batch |
| `call_bot/config.py` | `Settings(BaseSettings)` — frozen Pydantic Settings, reads from env vars. Fields: `bot_token`, `supabase_url`, `supabase_key`, `admin_ids: list[int]`, `manager_ids: list[int]`. Uses `SettingsConfigDict(frozen=True)` |
| `call_bot/errors.py` | Exception hierarchy: `CallBotError(Exception)` base with `message` attr → `ContactNotFoundError` (stores `contact_id`), `BatchExhaustedError` (no args, fixed message), `ImportValidationError` (stores `row: int|None`, `details: dict[str, Any]`) |
| `db/migrations/001_initial.sql` | Contacts table: `bigint` PK, `text` fields, `timestamptz` timestamps, CHECK constraints for field lengths, unique index on `phone`, `update_updated_at_column()` trigger |
| `docs/plans/2026-02-26-phase1-infrastructure.md` | Implementation plan with TDD steps for all 5 tasks |
| `tests/__init__.py` | Empty package init |
| `tests/conftest.py` | Autouse fixture `_disable_retries()` — `stamina.set_testing(True)` to disable retries in all tests |
| `tests/strategies.py` | Central Hypothesis strategies: `error_messages`, `contact_ids`, `row_numbers`, `error_details` |
| `tests/test_constants.py` | 2 tests: BATCH_SIZE value and type |
| `tests/test_config.py` | 3 tests: loads from env vars, frozen immutability, missing required field raises ValidationError |
| `tests/test_errors.py` | 12 tests: hierarchy (4), attributes (4), catchability (2), defaults (2) |
| `tests/test_errors_hypothesis.py` | 7 property-based tests: message roundtrip, contact_id preservation, ImportValidationError attributes, defaults |
### Changed Files

| File | What changed |
|------|-------------|
| `pyproject.toml` | Replaced weak mypy config with `strict = true`. Added `[tool.pytest.ini_options]` with `asyncio_mode = "strict"` and `testpaths = ["tests"]`. Added `[tool.mutmut]` section |
### How It Works
1. `Settings` loads config from environment variables at startup (no `.env` file reading — user fills `.env` manually)
2. All bot errors inherit from `CallBotError` — handlers catch by base class, router error handlers catch specific subclasses
3. `BATCH_SIZE = 10` used by future `BatchService` to determine contacts per manager
4. `001_initial.sql` creates the `contacts` table with auto-incrementing `bigint` PK, unique phone index for dedup, and auto-updating `updated_at` trigger
### Known Issues
- **mutmut v3 crashes** on this environment (flatpak symlink `FileNotFoundError`). Not a code issue — environment-specific. Will retry in Phase 3 when services have business logic worth mutating
- **PyCharm diagnostics timeout** — IDE MCP server not responding. Ruff + mypy provide sufficient coverage

## Phase 2 Prep: Database Infrastructure + Mock Server
**Date:** 2026-02-26
**Goal:** Set up `call_bot` Postgres schema in both Supabase projects, test DB infrastructure, port mock_server from koki-bot.
### Created Files

| File | Purpose |
|------|---------|
| `.env` | Prod Supabase keys: `SUPABASE_URL=fwpjgiqcytjurpjjhdzx`, `SUPABASE_KEY`, `ADMIN_IDS`, `MANAGER_IDS`. Gitignored |
| `.env.test` | Test Supabase keys: `ENV=test`, `SUPABASE_URL=plpqbgemyfpusdkcttjp`, `SUPABASE_KEY`. Gitignored |
| `tests/test_db_smoke.py` | 3 async tests: `test_can_connect_to_test_db`, `test_create_and_read_contact`, `test_cleanup_works`. Uses `call_bot` schema via real test Supabase |
| `tests/mock_server/` (12 files) | Ported from koki-bot. `MockTelegramBot` — full-lifecycle mock: creates `FakeTelegramServer` (aiohttp), patches `Bot.session`, runs `Dispatcher.feed_update`. `MockBot` — low-level mock for direct API testing. `ChatState` — tracks messages, forum topics, pins. `UpdateBuilder` — creates Telegram Update objects. `RequestTracker` — records API calls. `methods/` — handlers for 19 Telegram API methods |
### Changed Files

| File | What changed |
|------|-------------|
| `call_bot/common/constants.py` | Added `DB_SCHEMA: Final[str] = "call_bot"` — all queries use `supabase.schema(DB_SCHEMA)` |
| `call_bot/config.py` | Added `IS_TEST_MODE`, `_ENV_FILE` (auto-detects `.env.test` vs `.env`), `get_settings()` with `@lru_cache`. `SettingsConfigDict` now has `env_file`, `case_sensitive=False`, `extra="ignore"` |
| `db/migrations/001_initial.sql` | Rewritten: `CREATE SCHEMA call_bot`, `GRANT USAGE`, all objects prefixed `call_bot.`, `BEGIN/COMMIT` for atomicity, `GRANT ALL` + `ALTER DEFAULT PRIVILEGES` |
| `.gitignore` | Added `.env.test` (user request: not tracked in git) |
| `.env.example` | Added `ENV=` field |
| `pyproject.toml` | Added `python-dotenv>=1.1.0` to dev deps |
| `tests/conftest.py` | Full rewrite: `load_dotenv(.env.test)` before imports, `settings()` with `cache_clear()`, `supabase()` async fixture via `acreate_client`, `cleanup_db()` yield fixture, `create_test_contact()` helper |
| `tests/test_config.py` | Added `test_get_settings_returns_same_instance`, `test_loads_from_env_file`. Existing tests use `_env_file=None` to avoid `.env.test` fallback |
| `tests/strategies.py` | Fixed `categories=("L",)` tuple → `["L"]` list for mypy |
### How It Works
1. `config.py` checks `ENV=test` env var → selects `.env.test` or `.env` for settings
2. `tests/conftest.py` loads `.env.test` at module level BEFORE importing `call_bot` — ensures `IS_TEST_MODE=True`
3. `get_settings()` cached singleton — `cache_clear()` in tests for isolation
4. DB tests connect to real test Supabase (`plpqbgemyfpusdkcttjp`) using `call_bot` schema
5. Migration applied via Supabase Management API to both prod and test projects
6. `call_bot` schema exposed in PostgREST config on both projects
### Database Changes
- **Schema `call_bot`** created on both Supabase projects
- **PostgREST config** updated: `db_schema` and `db_extra_search_path` include `call_bot`
- **Test project:** `plpqbgemyfpusdkcttjp` — `public, meeting, leads, kok, call_bot`
- **Prod project:** `fwpjgiqcytjurpjjhdzx` — `public, meeting, leads, kok, call_bot`

## Phase 2: Models + Repository
**Date:** 2026-02-26
**Goal:** Create Contact Pydantic model, repository protocols (ContactReader/ContactWriter), and ContactRepository — the data access layer for `call_bot.contacts`.
### Created Files

| File | Purpose |
|------|---------|
| `call_bot/models/__init__.py` | Empty package init for `models` subpackage |
| `call_bot/models/contact.py` | `Contact(BaseModel)` with `ConfigDict(frozen=True)`. Fields match `call_bot.contacts` table: `id: int`, `phone: str`, 9 optional fields (`name`, `city`, `age`, `height`, `weight`, `children_count`, `has_cesarean`, `blood_type`, `source`), `created_at/updated_at: datetime`. Pydantic auto-parses ISO datetime strings from Supabase |
| `call_bot/services/__init__.py` | Empty package init for `services` subpackage |
| `call_bot/services/protocols.py` | Two `@runtime_checkable` Protocol interfaces: `ContactReader` (3 methods: `get_by_id`, `get_batch`, `get_by_phone`) and `ContactWriter` (2 methods: `bulk_insert`, `update`). Services depend on these, not on concrete `ContactRepository` |
| `call_bot/repositories/__init__.py` | Empty package init for `repositories` subpackage |
| `call_bot/repositories/contact_repo.py` | `ContactRepository` with `__slots__`. Takes `AsyncClient` in `__init__`. Helper `_table() -> Any` returns `self._client.schema(DB_SCHEMA).table("contacts")`. 5 async methods: `get_by_id` (raises `ContactNotFoundError`), `get_batch` (ordered by id asc), `get_by_phone` (returns `None` if missing), `bulk_insert` (early return 0 for empty list), `update` (raises `ContactNotFoundError`). All return `Contact` models via `model_validate()` |
| `docs/plans/2026-02-26-phase2-models-repository.md` | TDD implementation plan: 3 tasks (model, protocols, repo) with exact code, test commands, commit steps |
| `tests/models/__init__.py` | Empty package init |
| `tests/models/test_contact.py` | 10 unit tests in 4 classes: `TestContactCreation` (minimal/all/defaults), `TestContactFrozen` (rejects assignment), `TestContactValidation` (missing field, wrong type, ISO parsing), `TestContactRoundtrip` (dict roundtrip, JSON mode) |
| `tests/models/test_contact_hypothesis.py` | 2 property-based tests: `test_contact_roundtrip` (model_dump→model_validate for random inputs, 50 examples), `test_contact_minimal_always_valid` (required-only fields always valid) |
| `tests/repositories/__init__.py` | Empty package init |
| `tests/repositories/conftest.py` | `repo` fixture (creates `ContactRepository` with test Supabase), autouse `_with_clean_db` (applies `cleanup_db` to all repo tests) |
| `tests/repositories/test_contact_repo.py` | 15 integration tests in 6 classes: `TestContactRepositoryProtocols` (2: isinstance checks), `TestGetById` (2: happy path, not found), `TestGetBatch` (3: limit, ordering, empty), `TestGetByPhone` (2: found, not found), `TestBulkInsert` (3: multiple rows, empty list, readback), `TestUpdate` (3: updates fields, preserves unchanged, not found) |
### Changed Files

| File | What changed |
|------|-------------|
| `tests/conftest.py` | `create_test_contact()` now returns `Contact` model instead of `dict[str, Any]`. Added import of `Contact`, changed return to `Contact.model_validate(response.data[0])` |
| `tests/strategies.py` | Added 11 Contact-related strategies: `phones` (regex `\+7\d{10}`), `names`, `cities` (text\|None), `ages` (18-60\|None), `heights` (140-200\|None), `weights` (40-150\|None), `children_counts` (0-20\|None), `booleans_or_none`, `blood_types` (sampled from 8 types\|None), `sources` (4 options\|None), `aware_datetimes` (2020-2030 UTC) |
| `tests/test_db_smoke.py` | Changed dict access (`contact["phone"]`) to attribute access (`contact.phone`) to match new `Contact` return type from `create_test_contact()` |
### How It Works
1. `Contact` model is frozen Pydantic BaseModel — created from Supabase response dicts via `model_validate()`. ISO datetime strings auto-parsed
2. `ContactReader`/`ContactWriter` protocols define the interface — services will depend on these, not on `ContactRepository` directly
3. `ContactRepository` wraps Supabase client — `_table()` helper avoids repeating `self._client.schema(DB_SCHEMA).table("contacts")` in every method
4. All queries use `response.data` (always a list from Supabase), check `if not response.data:` for empty results
5. Integration tests run against real test Supabase (`plpqbgemyfpusdkcttjp`) — `cleanup_db` fixture auto-cleans before/after each test
### Test Results
- **150 tests pass** (27 new: 10 model unit + 2 hypothesis + 15 repo integration)
- Audit: complexity A (1.5 avg), 0 dead code, 0 security issues, 0 type issues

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
