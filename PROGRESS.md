# Progress
*(Phases 1–24 archived — see git history for details)*

*(Phases 25–37 archived — see git history: 06308af, db769d6, ee5cf38, c19e88e, 8de7379, 83b7563, 36aae96, bced9b0, 79e84eb, d532176, b98c984, a50fb05, d218e91, 3bc238c, 8600980, 0e34b49, 1a5a943)*

*(Phases 38–42 archived — see git history: 7be2bb0, 67a2019, Phase 40, eb7f6b3, f3c68f8)*

*(Phases 43–45 archived — see git history: 4e54e9c, 7f8f73c, 2d97f46)*

## Phase 46: Sentry + notify_error Removal (626b5ea)
**Date:** 2026-03-21
**Goal:** Replace manual `notify_error_topic` error notification mechanism with Sentry SDK. Simplify error middleware, remove notification plumbing.
### Deleted Files
| File | Reason |
|------|--------|
| `libs/common/notify_error.py` | Sentry replaces manual Telegram notifications |
| `tests/common/test_notify_error.py` | Tests for deleted file |
### Changed Files
| File | What changed |
|------|-------------|
| `pyproject.toml` | Added `sentry-sdk>=2.0` dependency |
| `libs/config.py` | Added `sentry_dsn: str` to `Settings`, `sentry_webhook_secret: str` to `CallBotConfig` |
| `main.py` | Added `sentry_sdk.init()`, removed `_notify_errors` closure, removed `notify` param from `create_dp()` |
| `call_bot/api/main.py` | Added `sentry_sdk.init()` in `create_app()` |
| `libs/middleware/dispatcher/error_handler.py` | Removed `__slots__`, `__init__`, `_notify` field, `NotifyCallback` type. `except Exception` now just logs (Sentry captures) |
| `libs/middleware/__init__.py` | Removed `NotifyCallback` type alias, removed `notify` param from `get_global_middleware()` |
| `call_bot/services/call_poller.py` | Removed `_settings` dep (only used for `notify_error_topic`), removed `notify_error_topic` calls |
| `call_bot/providers/call_poller.py` | Removed `Settings` from provider deps |
| `call_bot/features/trainee/handlers/card.py` | Upgraded `logger.warning` → `logger.error` for infra errors (SIP_NOT_FOUND, API_DOWN) in `on_call_impl()`. Removed `notify_error_topic` calls from `on_call`/`on_retry` |
| `call_bot/api/routes/unitalk.py` | Removed `notify_error_topic` import/call, removed `settings` from handler signature |
| `tests/middleware/test_error_handler.py` | Replaced `TestErrorNotification` with `TestUnhandledError` (3 tests: swallow, log, log-none-user) |
| `tests/services/test_call_poller.py` | Removed `_NOTIFY` patch, `_settings` from fixtures, renamed notify test |
| `tests/api/test_unitalk.py` | Renamed notify test, removed `bot.send_message` assertions |
### How It Works
**Sentry integration:**
1. `sentry_sdk.init(dsn=settings.sentry_dsn)` in both processes, guarded by `if settings.sentry_dsn:`
2. Sentry auto-discovers `LoggingIntegration` (captures ERROR+ as events) and `FastApiIntegration`
3. All `logger.exception()` calls → Sentry events automatically
4. Card handler infra errors upgraded to `logger.error()` → also captured by Sentry
**Error coverage after migration:**
- TelegramErrorMiddleware: `logger.exception()` → Sentry (was: + notify callback)
- CallPollerService: `logger.exception()` → Sentry (was: + notify_error_topic)
- on_call_impl infra errors: `logger.error()` → Sentry (was: `logger.warning()` + notify_error_topic in caller)
- Webhook store failure: `logger.exception()` → Sentry (was: + notify_error_topic)
### Rules Updated
| File | Change |
|------|--------|
| `.claude/rules/project-structure.md` | Removed `notify_error.py` entry |
| `.claude/rules/error-handling.md` | Rules #2, #3, #8 — Sentry replaces notify_error_topic |
| `.claude/rules/middleware.md` | Rules #11, #12, #13 — no notify callback |
| `.claude/rules/main.md` | Added sentry_sdk.init() to boot order (step 3) |
| `.claude/rules/dependency-injection.md` | Removed TelegramErrorMiddleware callback rule (#7) |
| `.claude/rules/development-plan.md` | Phase 46 done, current → 47 |
### Test Results
- **14 files changed:** 87 insertions, 281 deletions (net -194 lines)
- Affected tests: 179 passed (middleware + poller + API + trainee + models + common)
- Ruff clean, mypy clean (0 new errors, 1 pre-existing scan arg-type)
- Commits: 1f0686f → 626b5ea (8 commits)

## Phase 47: Lifecycle → Router Events (b08c7e7)
**Date:** 2026-03-21
**Goal:** Replace `LifecycleManager` + hook classes with aiogram's built-in `router.startup()` / `router.shutdown()`. Each feature owns its lifecycle.
### Created Files
| File | Purpose |
|------|---------|
| `call_bot/dev_hooks.py` | `register_dev_hooks()` — dev startup/shutdown on dp (debug only) |
| `tests/call_bot/test_dev_hooks.py` | 7 tests for dev hooks (register, flush, seed, cleanup, error resilience) |
| `tests/features/topic/test_lifecycle.py` | 5 tests for topic startup/shutdown (bot_info, menu, delete, suppress, skip) |
| `tests/features/trainee/test_lifecycle.py` | 1 test for trainee startup (restore pollers) |
### Deleted Files
| File | Reason |
|------|--------|
| `libs/lifecycle.py` | `LifecycleHook` + `LifecycleManager` replaced by router events |
| `call_bot/prod/` | Entire package — logic moved to topic `router.startup()` |
| `call_bot/dev/` | Entire package — replaced by `call_bot/dev_hooks.py` |
| `tests/libs/test_lifecycle.py` | Tests for deleted LifecycleManager |
| `tests/prod/` | Tests for deleted prod hooks |
| `tests/dev/` | Tests for deleted dev hooks |
### Changed Files
| File | What changed |
|------|-------------|
| `main.py` | Removed LifecycleManager, added `dp["dishka_container"]`, removed 7 imports, -33 lines |
| `call_bot/features/topic/__init__.py` | Added `router.startup()` (setup_bot_info + provide_menu) and `router.shutdown()` (delete menu) |
| `call_bot/features/trainee/__init__.py` | Added `router.startup()` (restore_active_pollers via dishka container) |
| `tests/test_main.py` | Removed broken `TestMain` class (patched non-existent functions) |
### How It Works
**aiogram router lifecycle:**
1. `dp.start_polling(bot)` → `emit_startup()` recursively through router tree
2. Topic router: `setup_bot_info(bot)` + `provide_menu(bot)` → stores `menu_msg_id` via nonlocal
3. Trainee router: `dispatcher["dishka_container"]` → `container.get(CallPollerService)` → `restore_active_pollers()`
4. Dev hooks (if debug): `storage.redis.flushdb()` + `seed_managers()`
5. On shutdown: topic deletes menu message, dev cleans up + flushes Redis
### Rules Updated
| File | Change |
|------|--------|
| `.claude/rules/project-structure.md` | Removed `lifecycle.py`, `prod/`, `dev/`. Added `dev_hooks.py` |
| `.claude/rules/main.md` | New boot order, feature lifecycle section |
| `.claude/rules/handlers.md` | Feature lifecycle rule |
| `.claude/rules/dependency-injection.md` | Container in startup handlers rule (#15) |
| `.claude/rules/development-plan.md` | Phase 47 done, current → 48 |
### Test Results
- **12 files changed:** net -442 lines deleted (hooks + lifecycle), +352 lines added (new tests + router events)
- New tests: 13 (7 dev_hooks + 5 topic lifecycle + 1 trainee lifecycle)
- Full suite: 501 passed
- Ruff clean, mypy clean (0 new errors)
- Commits: 2d97f46 → b08c7e7 (7 commits)

## Phase 48: Monorepo Preparation (816a8c6)
**Date:** 2026-03-22
**Goal:** Prepare call_bot for coexistence with visa_bot — namespace all identifiers so a second domain can be added without conflicts.
### Changed Files
| File | What changed |
|------|-------------|
| `call_bot/features/topic/__init__.py` | Router `"topic"` → `"call_topic"`, added `CallBotDescriptionTemplates` import |
| `call_bot/features/trainee/__init__.py` | Router `"trainee"` → `"call_trainee"` |
| `call_bot/features/__init__.py` | PRIORITY key `"trainee"` → `"call_trainee"` |
| `main.py` | `auto_discover` → `discover_call_features`, `get_all_providers` → `get_call_providers` |
| `call_bot/repositories/redis_session.py` | Key prefix `trainee:session` → `call:session` |
| `call_bot/repositories/redis_call_state.py` | Keys `trainee:call` → `call:state`, `trainee:calling` → `call:calling` |
| `call_bot/services/call_poller.py` | SCAN pattern + prefix updated |
| `libs/bot_info.py` | Parameterized: accepts name + descriptions as kwargs (no hardcoded templates) |
| `pyproject.toml` | `asyncio_mode = "strict"` → `"auto"` |
| 45 test files | Removed 363 `@pytest.mark.asyncio` decorators |
### Created Files
| File | Purpose |
|------|---------|
| `call_bot/templates/__init__.py` | Templates package |
| `call_bot/templates/bot_description.py` | `CallBotDescriptionTemplates` — domain-specific bot name/descriptions |
### Reorganized
| Before | After | Why |
|--------|-------|-----|
| `db/migrations/*.sql` (flat) | `db/migrations/libs/` + `db/migrations/call_bot/` | Domain separation for monorepo |
### Test Results
- 854 passed (ignoring pre-existing OCR/provider/DB failures)
- Ruff: 0 new errors
- Commits: 1847056 → 816a8c6 (5 commits)

## Phase 49: Test Reorganization — tests/call_bot/ + tests/libs/ (bcdfe6b)
**Date:** 2026-03-22
**Goal:** Split flat `tests/` into `tests/call_bot/` and `tests/libs/` to mirror source structure, preparing for monorepo.
### Structure After
```
tests/
├── conftest.py              # shared: env, stamina, supabase, cleanup, helpers
├── strategies.py            # shared: Hypothesis strategies
├── mock_server/             # shared: FakeTelegramServer (unchanged)
├── call_bot/                # ~65 test files
│   ├── features/trainee/    # handlers, render, templates, lifecycle
│   ├── features/topic/      # handlers, templates, lifecycle
│   ├── services/            # all call_bot services
│   ├── repositories/        # contact repo (DB) + Redis session/call_state
│   ├── api/                 # FastAPI webhook
│   ├── models/              # Contact, ContactState, enums, unitalk
│   ├── providers/           # call_bot providers
│   ├── templates/           # bot_description, card templates
│   ├── scenarios/           # multi-step E2E
│   └── common/              # active_pollers
└── libs/                    # ~25 test files
    ├── middleware/           # error, logging, lang, content_filter, manager_access
    ├── models/              # Manager, enums, protocols
    ├── repositories/        # manager repo (DB)
    ├── providers/           # InfraProvider, ManagerProvider
    ├── ocr/                 # OCR pipeline
    └── common/              # schedule_delete, message_tracker
```
### Key Decisions
- **Shared at root:** `conftest.py`, `strategies.py`, `mock_server/` — too many cross-references to move (15+ files import mock_server, 4 import strategies)
- **No import updates needed** — all `from tests.*` imports reference root modules that didn't move
- **`test_enums.py` split** — had both `libs.models.enums.ManagerRole` and `call_bot.models.enums.*` tests → split into two files
- **`features/manager/` dissolved** — middleware tests → `libs/middleware/`, template tests → `call_bot/features/trainee/`
- **`_with_clean_db` autouse fixture** preserved in both `call_bot/repositories/conftest.py` and `libs/repositories/conftest.py`
### Rules Updated
| File | Change |
|------|--------|
| `.claude/rules/project-structure.md` | Added test directory structure section |
| `.claude/rules/testing.md` | Added rule #18 (test dirs mirror source), updated rule #16 (conftest layering) |
| `.claude/rules/development-plan.md` | Phase 49 done |
### Test Results
- 910 passed (3 pre-existing failures in `test_integration_smoke.py`)
- No import updates needed — all tests found by pytest auto-discovery
- Commits: 7e47963 → bcdfe6b (5 commits)

## Phase 52: Production Deploy (7044755, 6cca1e0)
**Date:** 2026-03-23
**Goal:** Split bot and webhook into separate Docker containers, update .env format to `CALL__` prefix, deploy to EC2 server.
### Changed Files
| File | What changed |
|------|-------------|
| `deployment/call-bot/Dockerfile` | Removed `HEALTHCHECK` directive (now per-service in compose). Added `procps` package (provides `pgrep` for bot healthcheck — not included in `python:3.13-slim`) |
| `deployment/call-bot/compose.yaml` | Split single `bot` service into two: **bot** (`python main.py`, pgrep healthcheck, SIGINT) + **webhook** (`uvicorn call_bot.api.main:create_app --factory`, HTTP `/health` healthcheck, SIGTERM override). Caddy `depends_on` changed from `bot` to `webhook`. Both services: same image, 512M memory limit, read_only, no-new-privileges |
| `deployment/call-bot/Caddyfile` | `reverse_proxy bot:8080` → `reverse_proxy webhook:8080` |
| `.github/workflows/deploy.yml` | Updated .env generation: all domain vars now use `CALL__` prefix (e.g. `OWNER_GROUP_ID` → `CALL__TOPIC_GROUP_ID`). Added `SENTRY_DSN`. `docker compose pull bot webhook`. Health check waits for `webhook` (not `bot`). Added `docker compose restart caddy` after `up -d` (Caddyfile is a bind mount — compose doesn't detect changes) |
| `.env.example` | Rewritten to match current `Settings` + `CallBotConfig` model. All domain vars use `CALL__` prefix. Removed obsolete `OWNER_GROUP_ID`, `OWNER_THREAD_ID`, `TRAINEE_SIP_LINE`, `BOT_LANG` |
| `.claude/rules/development-plan.md` | Phase 52 updated with full step list |
### Created Files
| File | Purpose |
|------|---------|
| `docs/plans/2026-03-23-phase52-production-deploy.md` | Implementation plan — server state, file changes, failure modes, verification checklist |
| `supabase/migrations/20260304130000_drop_orphaned_status_index.sql` | `DROP INDEX IF EXISTS call_bot.idx_contacts_status_id` — unused composite index |
| `supabase/migrations/20260308100000_add_email_length_check.sql` | `ALTER TABLE public.managers ADD CONSTRAINT managers_email_length CHECK (email IS NULL OR char_length(email) <= 255)` |
### How It Works
**Architecture after:**
```
┌──────────────────────────────────────┐
│  Same Docker image (ghcr.io/...)     │
│                                      │
│  bot:     python main.py (polling)   │  ← SIGINT, pgrep healthcheck
│  webhook: uvicorn ... :8080 (HTTP)   │  ← SIGTERM, /health healthcheck
└──────────────────────────────────────┘
         │
         │ Caddy proxies to webhook:8080
         ▼
     ┌────────┐
     │ Caddy  │ :443 → webhook:8080
     └────────┘
```
**Deploy flow (CI):**
1. Push to `main` → GitHub Actions builds image → pushes to GHCR
2. SCP copies compose.yaml + Caddyfile to `/opt/bots-prod/`
3. SSH generates .env with `CALL__` prefix from GitHub Secrets
4. `docker compose pull bot webhook` (same image, one pull)
5. `docker compose up -d` → recreates changed containers
6. `docker compose restart caddy` → picks up new Caddyfile + DNS
7. Health check waits for webhook healthy (max 60s)
**Bug found during deploy:** Caddy returned 502 after `docker compose up -d` — the Caddyfile was updated (bind mount) but Caddy cached old DNS resolution (`bot:8080` → `webhook:8080`). Fixed by adding explicit `docker compose restart caddy` to deploy script (6cca1e0).
### Server Verification Results
- **3 containers running:** bot (healthy), webhook (healthy), caddy (healthy)
- Bot: 147MB RAM, `bot_starting` → `redis_connected` → `topic_menu_sent`
- Webhook: 143MB RAM, `api_starting` → `Uvicorn running on http://0.0.0.0:8080`
- `curl https://bots-prod.duckdns.org/health` → `{"status":"ok"}` (200)
- Total RAM: ~536MB used / 916MB total + 931MB swap free
- Disk: 3.8GB used / 8GB (47%) — no change (shared image layers)
- Commits: 7044755, 6cca1e0
