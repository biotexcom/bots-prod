# Progress
*(Phases 1–24 archived — see git history for details)*

*(Phases 25–37 archived — see git history: 06308af, db769d6, ee5cf38, c19e88e, 8de7379, 83b7563, 36aae96, bced9b0, 79e84eb, d532176, b98c984, a50fb05, d218e91, 3bc238c, 8600980, 0e34b49, 1a5a943)*

## Phase 38: Libs Foundation — Extract Base Errors, Utilities, Lifecycle, Logging (7be2bb0)
**Date:** 2026-03-16
**Goal:** Extract 5 pure-utility modules from `call_bot/` into `libs/`, fixing `libs → call_bot` cyclic dependency and preparing monorepo foundation.
### Created Files
| File | Purpose |
|------|---------|
| `libs/errors.py` | `BaseAppError` → `UserError` / `InfraError` — shared base error hierarchy for all bots |
| `libs/common/__init__.py` | Package init (empty) |
| `libs/common/schedule_delete.py` | Fire-and-forget message deletion (moved from `call_bot/common/`) |
| `libs/common/message_tracker.py` | FSMMessageTracker — bulk + named message ID tracking (moved from `call_bot/features/topic/services/`) |
| `libs/lifecycle.py` | `LifecycleHook` + `LifecycleManager` — startup/shutdown hooks (moved from `call_bot/`, Settings → Any) |
| `libs/logging_config.py` | `setup_logging(json_logs, noisy_loggers)` — structlog config (moved from `call_bot/`, added `noisy_loggers` param) |
| `tests/libs/__init__.py` | Test package init |
| `tests/libs/test_errors.py` | Merged error hierarchy tests — libs base + call_bot domain (25 tests) |
| `tests/libs/common/__init__.py` | Test package init |
| `tests/libs/common/test_schedule_delete.py` | Tests for moved schedule_delete (3 tests) |
| `tests/libs/common/test_message_tracker.py` | Merged message tracker tests — bulk + named (14 tests) |
| `tests/libs/test_lifecycle.py` | Tests for moved lifecycle (7 tests) |
| `tests/libs/test_logging_config.py` | Tests for moved logging_config + new noisy_loggers param (14 tests) |
### Changed Files
| File | What changed |
|------|-------------|
| `call_bot/errors.py` | Removed `CallBotError`, `UserError`, `InfraError` class definitions. Imports from `libs.errors`, `CallBotError = BaseAppError` alias. `__all__` for re-exports |
| `libs/ocr/errors.py` | `from call_bot.errors` → `from libs.errors` (fixes cyclic dep) |
| `libs/middleware/content_filter.py` | `from call_bot.common.schedule_delete` → `from libs.common.schedule_delete` |
| `call_bot/features/topic/middleware/topic_access.py` | Same schedule_delete import update |
| 9 handler files in `call_bot/features/topic/handlers/` | `from call_bot.features.topic.services.message_tracker` → `from libs.common.message_tracker` |
| `main.py` | `from call_bot.lifecycle` → `from libs.lifecycle`; `from call_bot.logging_config` → `from libs.logging_config` |
| `call_bot/prod/hooks.py` | `from call_bot.lifecycle` → `from libs.lifecycle` |
| `call_bot/dev/hooks.py` | `from call_bot.lifecycle` → `from libs.lifecycle` |
| `.claude/rules/error-handling.md` | Updated hierarchy diagram: `BaseAppError` at root with file locations |
| `.claude/rules/project-structure.md` | Added `libs/errors.py`, `libs/common/`, `libs/lifecycle.py`, `libs/logging_config.py`; removed old paths |
| `.claude/rules/development-plan.md` | Phase 38 done, current → 39 |
### Deleted Files
| File | Reason |
|------|--------|
| `call_bot/common/schedule_delete.py` | Moved to `libs/common/` |
| `call_bot/features/topic/services/message_tracker.py` | Moved to `libs/common/` |
| `call_bot/features/topic/services/__init__.py` | Directory became empty |
| `call_bot/lifecycle.py` | Moved to `libs/` |
| `call_bot/logging_config.py` | Moved to `libs/` |
| `tests/test_errors.py` | Merged into `tests/libs/test_errors.py` |
| `tests/common/test_schedule_delete.py` | Moved to `tests/libs/common/` |
| `tests/features/topic/test_message_tracker.py` | Merged into `tests/libs/common/test_message_tracker.py` |
| `tests/features/topic/services/test_message_tracker.py` | Merged into `tests/libs/common/test_message_tracker.py` |
| `tests/test_lifecycle.py` | Moved to `tests/libs/` |
| `tests/test_logging_config.py` | Moved to `tests/libs/` |
### How It Works
**A. Error hierarchy extraction:**
- `libs/errors.py` defines `BaseAppError` → `UserError` / `InfraError` (zero domain knowledge)
- `call_bot/errors.py` creates `CallBotError = BaseAppError` alias for backward compat — all 24 files importing from `call_bot.errors` continue to work unchanged
- `libs/ocr/errors.py` now imports from `libs.errors` instead of `call_bot.errors` — fixes the cyclic `libs → call_bot → libs` dependency
**B. Utility moves (verbatim):**
- `schedule_delete`, `message_tracker`, `lifecycle`, `logging_config` — pure moves with zero code changes (except `lifecycle.py`: `Settings` → `Any` to break `libs → call_bot` dep, and `logging_config.py`: added `noisy_loggers` param)
- All import references updated across 14 source files
**C. Test consolidation:**
- Two `test_message_tracker.py` files (bulk + named, 7+6=13 tests) merged into one (14 tests — shared fixture)
- `test_errors.py` expanded with `BaseAppError`/alias tests (25 total)
### Rules Updated
- `error-handling.md` — hierarchy diagram with file locations, `CallBotError = BaseAppError` note
- `project-structure.md` — libs/ section expanded, old paths removed
- `development-plan.md` — Phase 38 done, current → 39
### Test Results
- **944 tests pass** (1 new test: `test_custom_noisy_loggers_suppressed`)
- Ruff clean, mypy clean
- Manual mutation analysis: 3 mutants on `noisy_loggers` param, all killed
- Radon: all new libs files grade A
- Commit: 7be2bb0

## Phase 39: Models + Repos Extraction to libs/ (67a2019)
**Date:** 2026-03-17
**Goal:** Extract `Manager`, `ManagerRole`, `ManagerRepository`, and 6 Manager ISP protocols from `call_bot/` to `libs/` for monorepo sharing between `call_bot/` and future `visa_bot/`.
### Created Files
| File | Purpose |
|------|---------|
| `libs/models/__init__.py` | Re-exports `Manager`, `ManagerRole` |
| `libs/models/enums.py` | `ManagerRole(StrEnum)` — shared roles for all bots |
| `libs/models/manager.py` | `Manager(BaseModel, frozen)` — shared manager model |
| `libs/repositories/__init__.py` | Package init |
| `libs/repositories/protocols.py` | 6 Manager ISP protocols: `ManagerAuthChecker`, `ManagerRoleReader`, `ManagerListReader`, `ManagerActiveWriter`, `ManagerBulkWriter`, `ManagerBulkDeleter` |
| `libs/repositories/manager_repo.py` | `ManagerRepository(AsyncClient)` — Supabase wrapper for `public.managers` |
### Deleted Files
| File | Reason |
|------|--------|
| `call_bot/models/manager.py` | Moved to `libs/models/manager.py` — no re-export, all imports updated directly |
| `call_bot/repositories/manager_repo.py` | Moved to `libs/repositories/manager_repo.py` — no re-export |
### Changed Files
| File | What changed |
|------|-------------|
| `call_bot/models/enums.py` | Removed `ManagerRole` class — now only contains `BloodType`, `City`, `CesareanCount` (call_bot-specific) |
| `call_bot/repositories/protocols.py` | Removed 6 Manager protocols — now only contains 5 Contact protocols |
| `call_bot/services/dev_load.py` | Split import: `ContactBulkDeleter` from `call_bot`, `ManagerBulkDeleter`/`ManagerBulkWriter` from `libs` |
| `call_bot/providers/manager.py` | Updated imports to `libs.repositories` |
| `call_bot/providers/dev_load.py` | Updated `ManagerRepository` import to `libs.repositories` |
| 7 production files | Updated `ManagerRole`/`Manager`/protocol imports from `call_bot.*` → `libs.*` |
| 16 test files | Updated all Manager-related imports to `libs.*` |
| `.claude/rules/project-structure.md` | Added `libs/models/`, `libs/repositories/` sections. Updated `call_bot/models/`, `call_bot/repositories/` to reflect removals |
| `.claude/rules/architecture.md` | Rule #9: Manager protocols canonical in `libs/`, Contact protocols in `call_bot/` |
### Design Decisions
- **No re-exports** — all imports point directly to `libs.*`. User preference for clean dependency direction over backward compat safety net
- **Contact stays in call_bot** — domain-specific (`CesareanCount`, `BloodType`, `call_bot` schema). Only Manager is shared (`public.managers` table)
- **Zero `libs → call_bot` violations** — verified with `grep -r "from call_bot" libs/` = 0 results
### Test Results
- **944 tests pass** (0 new — pure refactoring)
- Ruff clean (only pre-existing E402 in DB test files), mypy clean
- Commit: 67a2019

## Phase 40: Config Extraction to libs/ (Phase 40)
**Date:** 2026-03-18
**Goal:** Move `call_bot/config.py` → `libs/config.py`. Introduce nested `CallBotConfig(BaseModel, frozen=True)` inside `Settings(BaseSettings)` with `env_nested_delimiter="__"`. Update `.env`, `.env.test`, all imports, all tests.
### Created Files
| File | Purpose |
|------|---------|
| `libs/config.py` | `CallBotConfig(BaseModel, frozen=True)` — call-bot domain settings (topic IDs, Unitalk, OCR, ngrok, dev seeds). `Settings(BaseSettings)` — shared settings (bot_token, supabase, redis) + `call: CallBotConfig` nested. `env_nested_delimiter="__"` parses `CALL__*` env vars into nested config. `_check_prod_required()` model_validator checks `redis_url`, `call.unitalk_api_token`, `call.unitalk_webhook_secret` in production. `get_settings()` with `@lru_cache` + `ENV=test` support |
### Deleted Files
| File | Reason |
|------|--------|
| `call_bot/config.py` | Moved to `libs/config.py` — no re-export, all imports updated directly |
### Changed Files — Source (18 files)
| File | What changed |
|------|-------------|
| `main.py` | Import: `libs.config.get_settings`. Field access: `settings.unitalk_webhook_secret` → `settings.call.unitalk_webhook_secret`, `settings.ngrok_auth_token` → `settings.call.ngrok_auth_token`, `settings.webhook_port` → `settings.call.webhook_port`, `settings.ngrok_domain` → `settings.call.ngrok_domain` |
| `call_bot/common/notify_error.py` | Import: `libs.config.Settings`. Field access: `settings.owner_group_id` → `settings.call.topic_group_id`, `settings.error_topic_id` → `settings.call.error_topic_id` |
| `call_bot/providers/unitalk.py` | Import: `libs.config.Settings`. Field access: `settings.unitalk_api_url` → `settings.call.unitalk_api_url`, `settings.unitalk_api_token` → `settings.call.unitalk_api_token` |
| `call_bot/providers/ocr.py` | Import: `libs.config.Settings`. Field access: `settings.aws_textract_*` → `settings.call.aws_textract_*`, `settings.gemini_api_key` → `settings.call.gemini_api_key` |
| `call_bot/features/topic/middleware/topic_access.py` | Import: `libs.config.get_settings`. Field access: `settings.owner_group_id` → `settings.call.topic_group_id`, `settings.owner_thread_id` → `settings.call.topic_thread_id` |
| `call_bot/features/topic/provide_menu.py` | Import: `libs.config.get_settings`. Same field renames as topic_access |
| `call_bot/features/trainee/dialog/windows/contact_card_actions.py` | Import: `libs.config.Settings`. Field access: `settings.sip_line` → `settings.call.sip_line` |
| `call_bot/services/dev_load.py` | Import (TYPE_CHECKING): `libs.config.Settings`. Field access: `settings.owner_telegram_id` → `settings.call.owner_telegram_id`, `settings.trainee_telegram_id` → `settings.call.trainee_telegram_id` |
| `call_bot/prod/hooks.py` | Import: `libs.config.Settings`. Field access: `settings.owner_group_id` → `settings.call.topic_group_id` |
| `call_bot/providers/{infra,webhook,storage,call_poller}.py` | Import only: `libs.config.Settings` (no field access changes — use top-level fields) |
| `call_bot/{middleware/error_handler,services/call_poller,webhook/server,webhook/unitalk,dev/hooks}.py` | Import only: `libs.config.Settings` |
| `.env` | All call-bot vars renamed with `CALL__` prefix: `OWNER_GROUP_ID` → `CALL__TOPIC_GROUP_ID`, `UNITALK_API_TOKEN` → `CALL__UNITALK_API_TOKEN`, etc. |
| `.env.test` | Same `CALL__` prefix renaming |
### Changed Files — Tests (16 files)
| File | What changed |
|------|-------------|
| `tests/conftest.py` | Import: `libs.config` |
| `tests/test_config.py` | Full rewrite: import `CallBotConfig`. Env vars renamed (`CALL__*`). Assertions use `settings.call.*`. New test: `test_nested_call_config_defaults` (verifies `CallBotConfig()` defaults). New test: `test_prod_rejects_empty_webhook_secret` |
| `tests/middleware/test_error_handler.py` | `Settings(...)` constructors use `call=CallBotConfig(...)` for domain fields. Explicit `call=CallBotConfig()` where no domain fields needed (prevents env leakage) |
| `tests/common/test_notify_error.py` | `_make_settings()` uses `call=CallBotConfig(topic_group_id=..., error_topic_id=...)` |
| `tests/webhook/test_unitalk_handler.py` | `_make_settings()` uses `call=CallBotConfig(topic_group_id=-100, error_topic_id=1)` |
| `tests/webhook/test_server.py` | `_make_settings()` uses explicit `call=CallBotConfig()` |
| `tests/scenarios/test_manager_flow.py` | `MockHolder.settings` uses `call=CallBotConfig(sip_line="10884")`. `sip_line=None` test updated |
| `tests/services/test_call_poller.py` | MagicMock: `settings.call.topic_group_id`, `settings.call.error_topic_id` |
| `tests/prod/test_hooks.py` | MagicMock: `settings.call.topic_group_id` |
| `tests/{features/topic/test_handlers,test_integration_smoke,scenarios/test_topic_flow,features/topic/handlers/test_managers}.py` | `_settings.owner_group_id` → `_settings.call.topic_group_id`, `_settings.owner_thread_id` → `_settings.call.topic_thread_id` |
| `tests/features/topic/{test_provide_menu,test_topic_access}.py` | MagicMock field access updated |
| `tests/providers/{test_infra_provider,test_unitalk_provider}.py` | Import updated, removed unnecessary `owner_group_id`/`owner_thread_id` from Settings constructor |
### Field Renaming
| Old (flat) | New (nested) | Env var |
|---|---|---|
| `settings.owner_group_id` | `settings.call.topic_group_id` | `CALL__TOPIC_GROUP_ID` |
| `settings.owner_thread_id` | `settings.call.topic_thread_id` | `CALL__TOPIC_THREAD_ID` |
| `settings.error_topic_id` | `settings.call.error_topic_id` | `CALL__ERROR_TOPIC_ID` |
| `settings.unitalk_*` | `settings.call.unitalk_*` | `CALL__UNITALK_*` |
| `settings.sip_line` | `settings.call.sip_line` | `CALL__SIP_LINE` |
| `settings.webhook_port` | `settings.call.webhook_port` | `CALL__WEBHOOK_PORT` |
| `settings.ngrok_*` | `settings.call.ngrok_*` | `CALL__NGROK_*` |
| `settings.owner_telegram_id` | `settings.call.owner_telegram_id` | `CALL__OWNER_TELEGRAM_ID` |
| `settings.trainee_telegram_id` | `settings.call.trainee_telegram_id` | `CALL__TRAINEE_TELEGRAM_ID` |
| `settings.gemini_api_key` | `settings.call.gemini_api_key` | `CALL__GEMINI_API_KEY` |
| `settings.aws_textract_*` | `settings.call.aws_textract_*` | `CALL__AWS_TEXTRACT_*` |
### Bugs Found and Fixed
- **Env leakage in tests**: `conftest.py` loads `.env.test` via `load_dotenv()`, setting `CALL__*` vars in process env. Tests constructing `Settings(...)` without explicit `call=CallBotConfig()` would pick up env values instead of defaults. Fixed by passing `call=CallBotConfig()` explicitly in tests that expect no domain config
### Rules Updated
| File | Change |
|------|--------|
| `.claude/rules/project-structure.md` | Added `libs/config.py`, removed `call_bot/config.py` |
| `.claude/rules/main.md` | Updated `get_settings()` reference to `libs.config.get_settings()` |
| `.claude/rules/development-plan.md` | Marked Phase 40 done, set current to Phase 41 |
### Test Results
- **945 tests pass** (2 new: `test_nested_call_config_defaults`, `test_prod_rejects_empty_webhook_secret`)
- Ruff clean, mypy clean on all changed files
- Manual mutation analysis: all 7 mutations killed

## Phase 41: Providers Extraction to libs/ (eb7f6b3)
**Date:** 2026-03-19
**Goal:** Move `InfraProvider` and `ManagerProvider` from `call_bot/providers/` to `libs/providers/`. Add shared Redis provider to `InfraProvider`. Update `WebhookProvider` to inject Redis from libs instead of creating its own. Update `main.py` container assembly to use both `get_libs_providers()` + `get_all_providers()`.
### Created Files
| File | Purpose |
|------|---------|
| `libs/providers/__init__.py` | `get_libs_providers() -> list[Provider]` — explicit list returning `[InfraProvider(), ManagerProvider()]`. No auto-discovery (only 2 providers — clear API contract) |
| `libs/providers/infra.py` | `InfraProvider(Provider)` — APP scope: `get_settings() -> Settings`, `get_supabase(settings) -> AsyncIterable[AsyncClient]`, `bot(settings) -> Bot`, `redis(settings) -> AsyncIterable[Redis]`. Redis uses `decode_responses=True` (matches previous WebhookProvider behavior) |
| `libs/providers/manager.py` | `ManagerProvider(Provider)` — REQUEST scope: `manager_repo(client) -> AnyOf[ManagerRepository, ManagerAuthChecker, ManagerRoleReader, ManagerListReader, ManagerActiveWriter, ManagerBulkWriter, ManagerBulkDeleter]`. Verbatim move from `call_bot/providers/manager.py` |
| `tests/libs/providers/__init__.py` | Test package init |
| `tests/libs/providers/test_libs_providers.py` | 4 tests: `test_returns_list` (exactly 2), `test_all_are_provider_instances`, `test_contains_expected_types` (exact order), `test_returns_fresh_instances` |
### Deleted Files
| File | Reason |
|------|--------|
| `call_bot/providers/infra.py` | Moved to `libs/providers/infra.py` — no re-export |
| `call_bot/providers/manager.py` | Moved to `libs/providers/manager.py` — no re-export |
### Changed Files
| File | What changed |
|------|-------------|
| `call_bot/providers/webhook.py` | Removed `redis_client()` method and `Settings` import — Redis now injected from `libs.providers.infra.InfraProvider`. Only `result_store(redis)` method remains |
| `main.py` | Added `from libs.providers import get_libs_providers`. Container assembly: `make_async_container(*get_all_providers())` → `make_async_container(*get_libs_providers(), *get_all_providers())` |
| `tests/providers/test_infra_provider.py` | Import: `call_bot.providers.infra` → `libs.providers.infra`. Added 2 new tests: `test_provides_bot`, `test_provides_redis_client` |
| `tests/providers/test_manager_provider.py` | Import: `call_bot.providers.manager` → `libs.providers.manager` |
| `tests/providers/test_providers.py` | Removed `InfraProvider`/`ManagerProvider` from `test_contains_expected_provider_types` expected set. All `TestProviderResolution` tests: `make_async_container(*get_all_providers())` → `make_async_container(*get_libs_providers(), *get_all_providers())`. `test_returns_list` assertion: `len >= 5` → `len >= 7` |
| `.claude/rules/dependency-injection.md` | Rule #6: updated to describe two-level provider assembly (`libs/providers/` + `call_bot/providers/`) |
| `.claude/rules/project-structure.md` | Added `libs/providers/` section (3 files). Removed `infra.py` and `manager.py` from `call_bot/providers/`. Updated `webhook.py` description |
### How It Works
**DI chain:** `libs InfraProvider` provides Settings, Supabase, Bot, Redis (APP scope) → consumed by both `libs ManagerProvider` (REQUEST scope, needs Supabase) and all `call_bot` providers (webhook needs Redis, unitalk needs Settings, etc.).
**Container assembly in main.py:**
```python
container = make_async_container(*get_libs_providers(), *get_all_providers())
```
Libs providers listed first — infrastructure available before domain providers resolve.
**Auto-discovery unchanged:** `call_bot/providers/__init__.py` still uses `pkgutil.iter_modules()` to scan its directory. After deleting `infra.py` and `manager.py`, they're simply not found — no code changes to discovery logic.
**Redis consolidation:** Previously `WebhookProvider` created its own Redis client. Now a single Redis instance from `InfraProvider` is shared. `StorageProvider` still creates its own `RedisStorage` internally (aiogram-specific key builder) — no type conflict.
### Rules Updated
| File | Change |
|------|--------|
| `.claude/rules/dependency-injection.md` | Rule #6: two-level provider assembly with `get_libs_providers()` + `get_all_providers()` |
| `.claude/rules/project-structure.md` | Added `libs/providers/`, updated `call_bot/providers/` |
### Test Results
- **952 tests pass** (7 new: 2 infra + 4 libs_providers + 1 pre-existing count change)
- Ruff clean, mypy clean
- Radon average A (1.92), bandit clean (0 medium/high)
- Manual mutation analysis: 6 mutations considered, all meaningful ones caught
- Zero `libs → call_bot` violations verified
- Commit: eb7f6b3

## Phase 42: Middleware Extraction to libs/ (f3c68f8)
**Date:** 2026-03-20
**Goal:** Parameterize and move all middleware to `libs/middleware/` with subdirectories (dispatcher/, feature/, dialog/). Remove all `call_bot/` imports from `libs/`. After this phase, `libs/` is fully self-contained.
### Created Files
| File | Purpose |
|------|---------|
| `libs/common/notify_error.py` | `format_error_message(exc, user_id) -> str` + `notify_error_topic(bot, chat_id, thread_id, error_text)` — new signature accepts primitives instead of `Settings` object. Eliminates `libs → call_bot` config dependency |
| `libs/middleware/dispatcher/__init__.py` | Package init |
| `libs/middleware/dispatcher/error_handler.py` | `TelegramErrorMiddleware(notify: NotifyCallback \| None)` — accepts `NotifyCallback` instead of resolving `Settings` from Dishka container. Handles `TelegramRetryAfter` (sleep+retry), `TelegramBadRequest` ("not modified" → swallow), `TelegramForbiddenError` (swallow), unhandled `Exception` (log + notify callback) |
| `libs/middleware/dispatcher/lang.py` | `LangMiddleware(supported: frozenset[str], default: str)` — parameterized language detection. Iterates `supported` set matching `code.startswith(s)`, falls back to `default`. Sets `_lang_var` ContextVar, resets in `finally` |
| `libs/middleware/dispatcher/logging_context.py` | `LoggingContextMiddleware` — pure move from `call_bot/`, binds `user_id`/`update_type` to structlog contextvars |
| `libs/middleware/dialog/__init__.py` | Package init |
| `libs/middleware/dialog/content_filter.py` | `ContentFilterMiddleware` — moved from `libs/middleware/content_filter.py` into `dialog/` subdirectory. Zero code changes |
| `libs/middleware/feature/__init__.py` | Package init |
| `libs/middleware/feature/topic_access.py` | `TopicAccessMiddleware(group_id: int, thread_id: int, allowed_roles: frozenset[ManagerRole], no_access_text: TextFactory)` — constructor params replace `get_settings()` call and hardcoded `== ManagerRole.OWNER`. Uses `role in self._allowed_roles` for flexible role check. `TextFactory = Callable[[], str]` for bilingual text (evaluated at request time) |
| `libs/middleware/feature/manager_access.py` | `ManagerAccessMiddleware(no_access_text: TextFactory, deactivated_text: TextFactory, allowed_roles: frozenset \| None, data_key: str)` — `TextFactory` callables for bilingual denial texts, `allowed_roles=None` means any role passes, `data_key` configures where manager is stored in `data[]`. New role check: `if self._allowed_roles is not None and manager.role not in self._allowed_roles` |
### Deleted Files
| File | Reason |
|------|--------|
| `call_bot/common/notify_error.py` | Moved to `libs/common/notify_error.py` with new signature |
| `call_bot/middleware/__init__.py` | `get_global_middleware()` moved to `libs/middleware/__init__.py` |
| `call_bot/middleware/error_handler.py` | Moved to `libs/middleware/dispatcher/` with callback pattern |
| `call_bot/middleware/lang.py` | Moved to `libs/middleware/dispatcher/` with parameterization |
| `call_bot/middleware/logging_context.py` | Moved to `libs/middleware/dispatcher/` (pure move) |
| `call_bot/features/topic/middleware/` | Entire directory deleted — `TopicAccessMiddleware` moved to `libs/middleware/feature/` |
| `call_bot/features/trainee/middleware/` | Entire directory deleted — `ManagerAccessMiddleware` moved to `libs/middleware/feature/` |
| `libs/middleware/content_filter.py` | Moved to `libs/middleware/dialog/content_filter.py` |
### Changed Files
| File | What changed |
|------|-------------|
| `libs/middleware/__init__.py` | Full rewrite: `get_global_middleware(notify: NotifyCallback \| None)` accepts callback param. Re-exports `ContentFilterMiddleware`, `ContentRule`, `TelegramErrorMiddleware`, `LangMiddleware`, `LoggingContextMiddleware`, `NotifyCallback`. `NotifyCallback = Callable[[Bot, Exception, int \| None], Awaitable[None]]` type alias |
| `main.py` | Added `_notify_errors` closure (captures `settings`): `format_error_message(exc, user_id)` → `notify_error_topic(bot, chat_id, thread_id, text)`. `create_dp()` gains `notify: NotifyCallback \| None` param. Imports from `libs.middleware` instead of `call_bot.middleware` |
| `call_bot/features/topic/__init__.py` | `setup()` now calls `get_settings()`, asserts `topic_group_id`/`topic_thread_id` not None, constructs `TopicAccessMiddleware(group_id=..., thread_id=..., allowed_roles=frozenset({ManagerRole.OWNER}), no_access_text=MenuTemplates.no_access)`. Same instance shared between message + callback_query |
| `call_bot/features/trainee/__init__.py` | `setup()` constructs `ManagerAccessMiddleware(no_access_text=AccessTemplates.no_access, deactivated_text=AccessTemplates.deactivated, data_key="trainee")`. Same instance shared |
| `call_bot/webhook/unitalk.py` | Import: `libs.common.notify_error`. Call: `notify_error_topic(bot, settings.call.topic_group_id, settings.call.error_topic_id, text)` |
| `call_bot/services/call_poller.py` | Import: `libs.common.notify_error`. Both `notify_error_topic` calls pass `self._settings.call.topic_group_id`/`error_topic_id` as separate args |
| `call_bot/features/trainee/dialog/windows/contact_card_actions.py` | Import: `libs.common.notify_error`. `notify_error_topic` call passes `settings.call.topic_group_id`/`error_topic_id` |
### Changed Tests
| File | What changed |
|------|-------------|
| `tests/common/test_notify_error.py` | Removed `Settings`/`CallBotConfig` construction — pass `chat_id`/`thread_id` primitives directly. 5 tests |
| `tests/middleware/test_error_handler.py` | Removed `Settings`/`CallBotConfig`/`dishka_container`. Middleware constructed with `notify=AsyncMock()`. Assertions check callback invocation. 8 tests |
| `tests/middleware/test_lang.py` | Import only: `libs.middleware.dispatcher.lang` |
| `tests/middleware/test_logging_context.py` | Import only: `libs.middleware.dispatcher.logging_context` |
| `tests/middleware/test_middleware_discovery.py` | All imports from `libs.middleware.*` |
| `tests/middleware/test_content_filter.py` | Patch path: `libs.middleware.dialog.content_filter.schedule_delete` |
| `tests/features/manager/test_content_filter.py` | Same patch path update |
| `tests/features/topic/test_topic_access.py` | Removed all `patch("...get_settings")`. Middleware constructed with params: `_make_mw()` factory. Patch: `libs.middleware.feature.topic_access.schedule_delete`. 7 tests |
| `tests/features/manager/test_access_middleware.py` | Middleware constructed with `_make_mw()` factory (callables + data_key). 8 tests |
| `tests/services/test_call_poller.py` | `mock_notify.call_args[0][2]` → `[0][3]` (4th positional arg after adding `chat_id`/`thread_id`) |
### How It Works
**A. Error notification decoupling:**
1. `notify_error_topic(bot, chat_id, thread_id, text)` — accepts primitives, no `Settings` knowledge
2. In `main.py`: `_notify_errors` closure captures `settings` at startup → passes `settings.call.topic_group_id`/`error_topic_id` to `notify_error_topic`
3. `TelegramErrorMiddleware(notify=_notify_errors)` — callback injected at construction, no Dishka resolution needed
**B. Middleware directory structure:**
```
libs/middleware/
├── __init__.py              # get_global_middleware(notify) + re-exports
├── dispatcher/              # Global middleware (error, logging, lang)
├── feature/                 # Feature-scoped middleware (topic_access, manager_access)
└── dialog/                  # Dialog-scoped middleware (content_filter)
```
**C. Parameterized feature middleware:**
- `TopicAccessMiddleware` receives `group_id`/`thread_id`/`allowed_roles`/`no_access_text` at construction in `setup()`
- `ManagerAccessMiddleware` receives `no_access_text`/`deactivated_text`/`allowed_roles`/`data_key` at construction
- `TextFactory = Callable[[], str]` enables bilingual texts (evaluated per-request after `LangMiddleware` sets language)
### Rules to Update
| File | Change needed |
|------|---------------|
| `.claude/rules/middleware.md` | Update import paths to `libs.middleware.*`, add subdirectory structure, `get_global_middleware(notify)` param, LangMiddleware parameterization |
| `.claude/rules/handlers.md` | Update middleware import paths for TopicAccessMiddleware and ManagerAccessMiddleware |
| `.claude/rules/project-structure.md` | Update `libs/middleware/` with full subdirectory structure, remove `call_bot/middleware/`, `call_bot/features/*/middleware/`, move `notify_error.py` to `libs/common/` |
| `.claude/rules/error-handling.md` | Update `notify_error_topic` signature and import path |
| `.claude/rules/dependency-injection.md` | Note: `TelegramErrorMiddleware` uses callback, not Dishka `Settings` resolution |
### Test Results
- **795 tests pass** (0 new — pure refactoring, all existing tests updated for new paths/signatures)
- Pre-existing `TextractClient` NameError in `libs/ocr/textract_service.py` causes OCR/provider/main tests to error (not related to this phase)
- Ruff clean, mypy clean (1 assertion added for `int | None` narrowing)
- Radon average A (4.5), bandit clean (0 medium/high), vulture clean
- Manual mutation analysis: 14 mutations checked, all killed by existing tests
- Zero `libs → call_bot` violations verified: `grep -r "from call_bot" libs/` = 0 results
- Commit: f3c68f8

## Phase 43: Redis Storage — RedisTraineeSession + RedisCallState (4e54e9c)
**Date:** 2026-03-20
**Goal:** Create two Redis repository classes (`RedisTraineeSession`, `RedisCallState`) that will replace three fragmented storage layers (dialog_data, FSM context, WebhookResultStore) in Phase 44. Add `CallResult(StrEnum)` and `ContactState(frozen dataclass)` models.
### Created Files
| File | Purpose |
|------|---------|
| `call_bot/models/call_state.py` | `ContactState(frozen=True, slots=True)` — complete call state for a single contact: `result: CallResult \| None`, `seconds_talk: int`, `started_at: float \| None`, `phone: str \| None`, `before_call_error: CallError \| None`, `retry_count: int`. Returned by `RedisCallState.get_state()` |
| `call_bot/repositories/redis_session.py` | `RedisTraineeSession(Redis)` — Redis hash at `trainee:session:{telegram_id}`. Methods: `save_batch(tid, batch, last_contact_id)`, `get_batch(tid) -> list[int] \| None`, `get_last_contact_id(tid) -> int \| None`, `save_msg_id(tid, msg_id)`, `get_msg_id(tid) -> int \| None`, `reset(tid)`. All with `@stamina.retry`, 72h TTL refreshed on reads |
| `call_bot/repositories/redis_call_state.py` | `RedisCallState(Redis)` — Redis hash at `trainee:call:{telegram_id}` + flag key `trainee:calling:{telegram_id}`. Methods: `set_calling(tid, cid, phone, started_at)`, `set_result(tid, cid, result, seconds_talk)`, `set_error(tid, cid, error)`, `get_state(tid, cid) -> ContactState`, `clear_calling(tid, cid)`, `has_result(tid, cid) -> bool`, `has_active_call(tid) -> bool` (O(1) via flag key), `prepare_retry(tid, cid)` (increments retry_count, clears state), `reset(tid)`. All with `@stamina.retry`. Flag key TTL 11min, hash TTL 72h |
| `call_bot/providers/trainee_session.py` | `TraineeSessionProvider(Provider)` — APP scope, provides `RedisTraineeSession` backed by shared Redis from `InfraProvider` |
| `call_bot/providers/call_state.py` | `CallStateProvider(Provider)` — APP scope, provides `RedisCallState` backed by shared Redis from `InfraProvider` |
| `docs/plans/2026-03-20-phase43-redis-storage.md` | Implementation plan — Redis key schema, 6 tasks across 4 chunks |
| `tests/models/test_call_state.py` | 9 tests: defaults, result/calling/error/retry values, frozen, slots, equality |
| `tests/repositories/test_redis_session.py` | 13 tests: save/get batch, overwrite, user isolation, last_contact_id, msg_id, reset, TTL verification |
| `tests/repositories/test_redis_call_state.py` | 28 tests: set_calling (flag, retry preservation, phone preservation), set_result (stores, clears flag, preserves retry, without prior calling, has_result), set_error (stores, clears flag, preserves retry), get_state (default, contact/user isolation), clear_calling (started_at, flag, preserves result), prepare_retry (increment, clears state, double), has_active_call, reset, TTL (flag shorter than hash) |
### Changed Files
| File | What changed |
|------|-------------|
| `call_bot/models/enums.py` | Added `CallResult(StrEnum)` with 4 members: `ANSWER`, `NOANSWER`, `BUSY`, `FAIL`. Updated `__all__` |
| `tests/models/test_enums.py` | Added `TestCallResult` class (5 tests): values, is_str, from_string, invalid_raises, has_exactly_four_members |
| `.claude/rules/project-structure.md` | Added `call_state.py`, `redis_session.py`, `redis_call_state.py`, `trainee_session.py`, `call_state.py` provider. Updated `enums.py` description to include `CallResult` |
| `.claude/rules/dependency-injection.md` | Added rule #11: `RedisTraineeSession + RedisCallState` — both APP scope, shared Redis from `InfraProvider` |
### How It Works
**Redis key schema:**
```
trainee:session:{telegram_id}     # Hash — TTL 72h (refreshed on read)
  batch         → JSON list of int (contact IDs)
  last_contact_id → str(int)
  msg_id        → str(int)

trainee:call:{telegram_id}        # Hash — TTL 72h (refreshed on read)
  {contact_id}  → JSON {started_at, phone, result, seconds_talk,
                         before_call_error, retry_count}

trainee:calling:{telegram_id}     # String "1" — TTL 11min
  (flag for O(1) has_active_call check)
```
**Read-modify-write pattern:** `_get_raw()` reads existing JSON blob for a contact, mutating methods merge new fields into it, `_save_raw()` writes back with pipeline (hset + expire + optional flag set/clear). Non-atomic but safe — one trainee per telegram_id, sequential UI interactions.
**TTL strategy:** 72h is a safety net, not a business limit. Read methods refresh TTL on every access. While trainee is active, TTL resets continuously. Calling flag has shorter 11min TTL (slightly > 10min poller timeout) — auto-expires if poller crashes.
### Design Decisions
- **No Protocols yet** — deferred to Phase 44 when consumers (handlers) are created (YAGNI)
- **`set_result(result: str)` accepts raw string** — webhook/poller passes raw Unitalk strings; validation at read time via `CallResult(data["result"])` in `get_state()`
- **Batch is `list[int]`** — single-field TypedDict is over-engineered; Phase 44 will add TypedDict if needed
- **`__slots__`** on both Redis classes — one instance per app, slots for consistency with architecture rules
### Rules Updated
| File | Change |
|------|--------|
| `.claude/rules/project-structure.md` | Added 5 new files to call_bot/ sections |
| `.claude/rules/dependency-injection.md` | Added rule #11 for Redis providers |
| `.claude/rules/development-plan.md` | Phase 43 done, current → 44 |
### Test Results
- **66 new tests pass** (5 enum + 9 dataclass + 13 session + 28 call_state + 11 existing enum tests)
- Ruff clean, mypy clean (4 `type: ignore[misc]` on Redis `hget` matching project convention)
- Radon average A (1.42), bandit clean (0 issues), vulture clean (0 dead code)
- Manual mutation analysis: 25+ mutations checked across all 4 production files, all killed
- Commit: 4e54e9c
