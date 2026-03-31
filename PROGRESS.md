# Progress
*(Phases 1–24 archived — see git history for details)*

*(Phases 25–37 archived — see git history: 06308af, db769d6, ee5cf38, c19e88e, 8de7379, 83b7563, 36aae96, bced9b0, 79e84eb, d532176, b98c984, a50fb05, d218e91, 3bc238c, 8600980, 0e34b49, 1a5a943)*

*(Phases 38–42 archived — see git history: 7be2bb0, 67a2019, Phase 40, eb7f6b3, f3c68f8)*

*(Phases 43–47 archived — see git history: 4e54e9c, 7f8f73c, 2d97f46, 626b5ea, b08c7e7)*

*(Phases 48–52 archived — see git history: 816a8c6, bcdfe6b, 7044755)*

## Phase V1: visa_bot Foundation (56d48f4..005af0d)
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

## Phase V1: visa_bot Foundation (56d48f4..005af0d)
**Date:** 2026-03-25
**Goal:** Create visa_bot package foundation — SQL migration (8 tables), Pydantic models, VisaBotConfig, enums, date utilities, error hierarchy.
### Created Files
| File | Purpose |
|------|---------|
| `db/migrations/visa_bot/001_initial.sql` | Schema + 8 tables (girls, passports, stays, extensions, programs, blacklist, post_birth_records, post_birth_phones) + indexes on all FK columns + grants |
| `visa_bot/__init__.py` | Package marker |
| `visa_bot/errors.py` | `VisaBotError = BaseAppError` alias + `GirlNotFoundError(girl_id: UUID)` |
| `visa_bot/common/constants.py` | `DB_SCHEMA: Final[str] = "visa_bot"` |
| `visa_bot/common/date_utils.py` | `parse_date("DD.MM.YYYY")`, `format_date_ru(date) → "25 мар"`, `today_for_country(Country) → date` with timezone mapping (Europe/Kyiv, Europe/Chisinau, Asia/Tashkent) |
| `visa_bot/models/enums.py` | 6 StrEnum classes: `Country(ua/md/uz)`, `GirlStatus(active/archived/paused)`, `FinishReason`, `ExtensionType(dms_extension/deportation/residence_permit)`, `StaySource(photo/manual)`, `ProgramStatus(active/born/miscarriage)` |
| `visa_bot/models/girl.py` | `Girl(BaseModel, frozen)` — 11 fields matching visa_bot.girls table |
| `visa_bot/models/passport.py` | `Passport(BaseModel, frozen)` — passport_number, full_name, valid_until, is_current, file_id |
| `visa_bot/models/stay.py` | `Stay(BaseModel, frozen)` — entry_date, exit_date (nullable = in country), source, file_id |
| `visa_bot/models/extension.py` | `Extension(BaseModel, frozen)` — country (always ua), type, end_date, file_id |
| `visa_bot/models/program.py` | `Program(BaseModel, frozen)` — program_number, pregnancy_days, birth_date, status |
### Changed Files
| File | What changed |
|------|-------------|
| `libs/i18n.py` | `_t(ru, uz)` → `_t(ru, uz=None)`: uz now optional, returns ru when not provided (for visa_bot Russian-only templates) |
| `libs/config.py` | Added `VisaBotConfig(BaseModel, frozen)` with `topic_group_id`, `topic_thread_id`. Added `visa: VisaBotConfig` to `Settings` |
| `.env.example` | Added `VISA__` prefix section |
### Test Results
- 68 visa_bot tests + all existing call_bot tests pass
- Ruff clean, mypy strict clean
- Plan: `docs/plans/2026-03-25-phase-v1-foundation.md`
- Commits: 56d48f4..005af0d (9 commits)

## Phase V2: Repositories + Visa Calculator (c4f8152..78ebdb3)
**Date:** 2026-03-26
**Goal:** Create all 7 visa_bot repositories + visa calculator with 90/180 sliding window algorithm for all UA/MD/UZ visa status flows.
### Schema Cleanup (before repos)
Removed `can_return` and `no_return_reason` from `girls` table — duplicated with `post_birth_records` where they belong. Re-add logic (V4b) will query `post_birth_records` directly.
### Created Files
| File | Purpose |
|------|---------|
| `visa_bot/models/blacklist.py` | `Blacklist(BaseModel, frozen)` — reason, removed_at, remove_reason |
| `visa_bot/models/post_birth.py` | `PostBirthRecord(BaseModel, frozen)` + `PostBirthPhone(BaseModel, frozen)` |
| `visa_bot/models/visa_result.py` | `VisaStatusType(StrEnum)` — 9 statuses (bezvis, dms_extension, overstay, deportation, residence_permit, trp_grace, trp_overstay, home, not_in_country). `VisaResult(@dataclass frozen, slots)` — country, status, entry_date, stay_days, days_available, exit_deadline, overstay_days, etc. |
| `visa_bot/repositories/protocols.py` | 17 ISP protocols: `GirlByIdReader`, `GirlListReader`, `GirlWriter`, `PassportCurrentReader`, `PassportListReader`, `PassportWriter`, `PassportByNumberReader`, `StayListReader`, `StayWriter`, `ExtensionReader`, `ExtensionWriter`, `ProgramReader`, `ProgramListReader`, `ProgramWriter`, `BlacklistReader`, `BlacklistWriter`, `PostBirthReader`, `PostBirthWriter` |
| `visa_bot/repositories/girl_repo.py` | `GirlRepository` — `get_by_id`, `get_all_active`, `create`, `update`. `@stamina.retry`, `__slots__`, raises `GirlNotFoundError` |
| `visa_bot/repositories/passport_repo.py` | `PassportRepository` — `get_current`, `get_all`, `create`, `deactivate_all`, `find_by_number` |
| `visa_bot/repositories/stay_repo.py` | `StayRepository` — `get_by_girl`, `get_recent(limit=3)`, `create`, `close(stay_id, exit_date)` |
| `visa_bot/repositories/extension_repo.py` | `ExtensionRepository` — `get_all`, `create` |
| `visa_bot/repositories/program_repo.py` | `ProgramRepository` — `get_active`, `get_all`, `create`, `update` |
| `visa_bot/repositories/blacklist_repo.py` | `BlacklistRepository` — `get_active`, `create`, `remove(blacklist_id, remove_reason, *, removed_at: date)` |
| `visa_bot/repositories/post_birth_repo.py` | `PostBirthRepository` — two tables (`_records()`, `_phones()`): `get_by_program`, `get_phones`, `create`, `add_phones` |
| `visa_bot/services/visa_calculator.py` | `calculate(stays, extensions, country, control_date) → VisaResult`. Pure functions: `_calc_days_in_window` (90/180 sliding window with TRP exclusion), `_calc_bezvis_deadline` (day-by-day simulation), `_calc_bezvis`, `_calc_dms`, `_calc_trp` (active/grace/overstay), `_calc_home`, `_calc_not_in_country`, `_calc_first_available` |
| `db/migrations/visa_bot/002_add_missing_indexes.sql` | 4 missing indexes: `stays.passport_id`, `extensions.passport_id`, `post_birth_records.program_id`, `passports.passport_number` |
| `tests/visa_bot/conftest.py` | `delete_all_visa()`, `create_test_girl()`, `create_test_passport()`, `create_test_stay()`, `create_test_extension()`, `create_test_program()` |
| `tests/visa_bot/repositories/conftest.py` | `cleanup_visa_db` fixture with `xdist_group("db")`, autouse `_with_clean_db` |
### Changed Files
| File | What changed |
|------|-------------|
| `visa_bot/errors.py` | Added `PassportNotFoundError(girl_id: UUID)` |
| `db/migrations/visa_bot/001_initial.sql` | Removed `can_return boolean` and `no_return_reason text` from girls table |
| `visa_bot/models/girl.py` | Removed `can_return: bool | None` and `no_return_reason: str | None` fields |
### How It Works
**Calculator algorithm (90/180 sliding window):**
1. Window: `[control_date - 179 days, control_date]` — 180 days inclusive
2. Count all stay days in window for the country, excluding TRP-covered days
3. `days_available = 90 - days_used`
4. `_calc_bezvis_deadline`: iterates day-by-day from entry to find when total hits 90 (handles old stays falling off the window)
5. TRP exclusion: `_get_trp_periods(extensions)` extracts `(created_at.date(), end_date)` tuples, subtracted from stay days in window
6. Priority: TRP → DMS extension → bezvis/overstay → deportation
### Test Results
- 151 visa_bot tests pass (77 model/util + 52 repo DB + 22 calculator)
- Ruff clean, mypy strict clean
- All repos verified via `isinstance(repo, Protocol)` checks
- Plan: `docs/plans/2026-03-26-phase-v2-repos-calculator.md`
- Commits: c4f8152..78ebdb3 (15 commits)

## Phase V3: Skeleton + Menu + Bot Description (b3f229c..4780b53)
**Date:** 2026-03-26
**Goal:** Create visa_bot feature skeleton (Dishka providers, topic setup with middleware, menu, clear handler), extract shared code to libs, migrate call_bot to shared libs, combined bot description.
### Created Files (libs — shared)
| File | Purpose |
|------|---------|
| `libs/templates/__init__.py` | Package marker |
| `libs/templates/topic.py` | `TopicTemplates` — `no_access()`, `use_menu_buttons()`, `cleared()`. Shared middleware + handler texts for both domains |
| `libs/templates/bot_description.py` | `BotDescriptionTemplates` — `bot_name()` ("Bitoexcom Bot"), `description_ru()`, `description_uz()`, `short_description_ru()`, `short_description_uz()`. Set once from main.py |
| `libs/common/provide_menu.py` | `provide_menu(bot, *, group_id, thread_id, header, keyboard, log_prefix) → int | None` — sends menu message at startup. `delete_menu(bot, *, group_id, msg_id, log_prefix)` — deletes at shutdown. Both parameterized, shared |
| `libs/common/clear_handler.py` | `create_clear_router(*, name, callback_cls, action_value, log_event) → Router` — generic clear sub-router, uses `FSMMessageTracker.clear_all()` + `TopicTemplates.cleared()` |
| `libs/common/discovery.py` | `discover_routers(package_path, package_name, priority)` + `discover_providers(package_path, package_name)` — shared auto-discovery via `pkgutil.iter_modules` |
### Created Files (visa_bot)
| File | Purpose |
|------|---------|
| `visa_bot/features/__init__.py` | `auto_discover()` using `libs.common.discovery.discover_routers`, `PRIORITY` dict |
| `visa_bot/features/topic/__init__.py` | `setup() → Router` — `TopicAccessMiddleware` (group_id + thread_id, OWNER only) + `ContentFilterMiddleware` (empty rules = block all messages) + lifecycle (provide_menu/delete_menu) |
| `visa_bot/features/topic/callbacks.py` | `VisaMenuAction(StrEnum)` — ADD_GIRL, GIRL_LIST, CLEAR. `VisaTopicMenuCallback(CallbackData, prefix="visa_menu")` |
| `visa_bot/features/topic/states.py` | `VisaTopicSG(StatesGroup)` — empty placeholder for future phases |
| `visa_bot/features/topic/menu.py` | `MenuItem(@dataclass)`, `MENU_ITEMS` (3 buttons), `build_menu_keyboard() → InlineKeyboardMarkup` |
| `visa_bot/features/topic/templates/menu.py` | `MenuTemplates` — `header()`, `btn_add_girl()`, `btn_girl_list()`, `btn_clear()` (Russian only) |
| `visa_bot/features/topic/templates/__init__.py` | Re-exports `MenuTemplates` |
| `visa_bot/features/topic/handlers/__init__.py` | `register_all(router)` — includes clear via `libs.common.clear_handler.create_clear_router` |
| `visa_bot/providers/__init__.py` | `get_all_providers()` using `libs.common.discovery.discover_providers` |
| `visa_bot/providers/girl.py` | `GirlProvider` — REQUEST scope, `AnyOf[GirlRepository, GirlByIdReader, GirlListReader, GirlWriter]` |
| `visa_bot/providers/passport.py` | `PassportProvider` — REQUEST scope, `AnyOf[..., PassportCurrentReader, PassportListReader, PassportWriter, PassportByNumberReader]` |
| `visa_bot/providers/stay.py` | `StayProvider` — REQUEST scope, `AnyOf[..., StayListReader, StayWriter]` |
| `visa_bot/providers/extension.py` | `ExtensionProvider` — REQUEST scope, `AnyOf[..., ExtensionReader, ExtensionWriter]` |
| `visa_bot/providers/program.py` | `ProgramProvider` — REQUEST scope, `AnyOf[..., ProgramReader, ProgramListReader, ProgramWriter]` |
| `visa_bot/providers/blacklist.py` | `BlacklistProvider` — REQUEST scope, `AnyOf[..., BlacklistReader, BlacklistWriter]` |
| `visa_bot/providers/post_birth.py` | `PostBirthProvider` — REQUEST scope, `AnyOf[..., PostBirthReader, PostBirthWriter]` |
### Changed Files
| File | What changed |
|------|-------------|
| `main.py` | Added visa_bot imports (`discover_visa_features`, `get_visa_providers`). `make_async_container` includes `*get_visa_providers()`. `create_dp` includes visa features. `setup_bot_info()` called from main (not feature startup) with `BotDescriptionTemplates as t` |
| `call_bot/features/topic/__init__.py` | Removed `setup_bot_info` call + `CallBotDescriptionTemplates` import. Uses `TopicTemplates` from libs (not `MenuTemplates`) for middleware texts. Uses `provide_menu`/`delete_menu` from libs |
| `call_bot/features/topic/templates/menu.py` | Removed `no_access()`, `use_menu_buttons()` (→ libs). Removed all `uz=` translations — Russian only |
| `call_bot/features/topic/templates/*.py` (9 files) | Removed `uz=` translations from all `_t()` calls — Russian only |
| `call_bot/features/topic/handlers/__init__.py` | Uses `create_clear_router` from libs instead of local clear.py |
| `call_bot/features/__init__.py` | Uses `discover_routers` from `libs.common.discovery` |
| `call_bot/providers/__init__.py` | Uses `discover_providers` from `libs.common.discovery` |
### Deleted Files
| File | Reason |
|------|--------|
| `call_bot/features/topic/provide_menu.py` | Replaced by `libs/common/provide_menu.py` |
| `call_bot/features/topic/handlers/clear.py` | Replaced by `libs/common/clear_handler.py` |
| `call_bot/templates/bot_description.py` | Replaced by `libs/templates/bot_description.py` |
### How It Works
**Menu lifecycle (shared):**
1. `setup()` registers `@router.startup()` → calls `provide_menu(bot, group_id=..., log_prefix="visa")` → sends InlineKeyboardMarkup to forum topic → stores `menu_msg_id`
2. `setup()` registers `@router.shutdown()` → calls `delete_menu(bot, group_id=..., msg_id=menu_msg_id, log_prefix="visa")` → safe delete with TelegramAPIError catch
**Feature discovery:**
1. `main.py` calls `discover_visa_features()` → `discover_routers()` scans `visa_bot/features/` subpackages → finds `topic/` → calls `setup()` → returns Router
2. `main.py` calls `get_visa_providers()` → `discover_providers()` scans `visa_bot/providers/` → finds 7 Provider subclasses → instantiates
3. Both added to Dispatcher and Dishka container alongside call_bot equivalents
**Middleware chain (visa topic):**
1. TopicAccessMiddleware (outer, msg + cbq) — checks group_id + thread_id + OWNER role
2. ContentFilterMiddleware (outer, msg only) — blocks ALL messages (empty rules in V3), replies with "Используйте кнопки меню"
3. Clear callback passes through (callbacks bypass ContentFilter)
### Test Results
- 1097 total tests pass (excluding 3 pre-existing smoke test failures)
- 37 new V3 tests: 6 template, 3 callback/states, 6 menu keyboard, 7 setup/middleware, 9 provider compliance, 2 provide_menu, 2 clear_handler, 2 bot description
- Ruff clean, mypy clean
- Plan: `docs/plans/2026-03-26-phase-v3-skeleton-menu.md`
- Commits: b3f229c..4780b53 (12 commits)

## Phase V4a: Add Girl — Main Flow (57504bc..46df6ad)
**Date:** 2026-03-27
**Goal:** OCR passport photo (Textract → Gemini), create girl + passport in DB. Happy path only — no duplicate detection (V4b).
### Created Files
| File | Purpose |
|------|---------|
| `libs/providers/ocr.py` | `OcrInfraProvider` (APP: TextractService, GeminiService, OcrPipeline) — shared between domains |
| `visa_bot/models/ocr.py` | `PassportOcrResult(BaseModel)` — Gemini structured output for visa passport |
| `visa_bot/models/add_girl_result.py` | `AddGirlResult(frozen dataclass)` — service result |
| `visa_bot/services/protocols.py` | `PassportPhotoRecognizer` + `GirlCreator` protocols |
| `visa_bot/services/passport_ocr.py` | `VisaPassportRecognizer` — visa-specific prompt + validation |
| `visa_bot/services/add_girl_service.py` | `AddGirlService` — create girl + passport from OCR data |
| `visa_bot/features/topic/templates/add_girl.py` | `AddGirlTemplates` — passport photo + result texts |
| `visa_bot/features/topic/handlers/add_girl/__init__.py` | `create_router()` — assembles sub-routers |
| `visa_bot/features/topic/handlers/add_girl/photo.py` | Callback entry + photo + OCR + create girl + `_safe_edit` |
| `visa_bot/providers/ocr.py` | `VisaOcrProvider` (APP: VisaPassportRecognizer → PassportPhotoRecognizer) |
| `visa_bot/providers/add_girl.py` | `AddGirlProvider` (REQUEST: AddGirlService → GirlCreator) |
### Changed Files
| File | What changed |
|------|-------------|
| `libs/config.py` | Moved OCR config (gemini_api_key, aws_textract_*) from CallBotConfig to root Settings |
| `libs/providers/__init__.py` | Added `OcrInfraProvider` to `get_libs_providers()` |
| `call_bot/providers/ocr.py` | Removed TextractService/GeminiService/OcrPipeline provides (now in libs); only CallPassportRecognizer |
| `visa_bot/common/date_utils.py` | Added `format_date_full_ru(d: date) -> str` ("29 Июл 1990") |
| `visa_bot/features/topic/states.py` | Added `waiting_passport_photo` FSM state |
| `visa_bot/features/topic/__init__.py` | Added ContentFilter rule for `waiting_passport_photo` (photo + document) |
| `visa_bot/features/topic/handlers/__init__.py` | Included add_girl sub-router |
| `visa_bot/features/topic/templates/__init__.py` | Re-exported `AddGirlTemplates` |
| `.env.example` | Moved OCR env vars from `CALL__` section to root |
### How It Works
**Add girl flow (happy path):**
1. Manager clicks "➕ Добавить девушку" → `on_add_girl` callback → FSM `waiting_passport_photo`
2. Bot: "📸 Загрузите фото загранпаспорта"
3. Manager sends photo (compressed or document image/*)
4. ContentFilter allows photo/document, blocks other content types
5. Handler sends "⏳ Обрабатываю фото..." (`_safe_edit` pattern)
6. OcrPipeline: download → preprocess (PIL, thread) → Textract → raw text
7. GeminiService: raw text → PassportOcrResult (structured JSON)
8. VisaPassportRecognizer: validates required fields + date format
9. AddGirlService: creates girl + passport in DB
10. `_safe_edit`: edits "⏳" → "✅ Девушка добавлена: ..." (fallback to send if edit fails)
**Error handling:**
- `OcrExtractionError` (bad photo): edit "⏳" → "❌ Не удалось распознать:\n{reason}", stay in state (retry)
- `OcrApiError` (Textract/Gemini down): edit "⏳" → "⚠️ Сервис недоступен", re-raise → middleware
- `_safe_edit`: catches `TelegramBadRequest`/`TelegramNotFound`, falls back to `send_message`
**Architecture decisions:**
- OCR infra (Textract, Gemini, Pipeline) extracted to `libs/providers/ocr.py` — shared between call_bot and visa_bot
- OCR config moved from `CallBotConfig` to root `Settings` (env vars: `CALL__GEMINI_API_KEY` → `GEMINI_API_KEY`)
- `PassportPhotoRecognizer` protocol (what it does) vs `VisaPassportRecognizer` class (implementation)
- `AddGirlResult` in `models/` (follows `CardData`, `ImportResult` pattern)
- Handler directory `add_girl/` prepared for V4b sub-routers (duplicate_confirm, blacklist_restore, restore_reason)
- `typing.md` updated: `from __future__ import annotations` preferred over `TYPE_CHECKING`
### Test Results
- 1133 passed (2 pre-existing smoke test failures unrelated)
- 40+ new tests: 8 model, 6 recognizer, 6 service, 6 template, 2 provider compliance, 7 handler, 4 date formatting, 3 config
- Ruff clean, mypy clean
- Plan: `docs/plans/2026-03-27-phase-v4a-add-girl-main-flow.md`
- Commits: 57504bc..46df6ad (12 commits)

## Phase 58: SIP Cause Codes (79399d9..89bfba4)
**Date:** 2026-03-29
**Goal:** Map Unitalk `(state, cause)` composite key to card templates and call button visibility, replacing state-only mapping. Based on real data: 866 outbound calls, 7 distinct `(state, cause)` combinations.
### Created Files
| File | Purpose |
|------|---------|
| `docs/plans/2026-03-29-phase58-sip-cause-codes.md` | Implementation plan — 8 tasks, TDD, subagent-driven |
### Changed Files
| File | What changed |
|------|-------------|
| `call_bot/models/enums.py` | Added `SipCause(IntEnum)` with 13 Q.850 codes (NUMBER_NOT_EXISTS=1, NORMAL_CLEARING=16, USER_BUSY=17, etc.). Added `BUSYOUT = "BUSYOUT"` to `CallResult` (now 7 members). Import `IntEnum` added |
| `call_bot/models/unitalk.py` | Added `cause: int \| None = None` to both `CallData` and `HistoryCallEntry` Pydantic models |
| `call_bot/models/call_state.py` | Added `cause: int \| None = None` to `ContactState` frozen dataclass (None during CALLING, int after result) |
| `call_bot/repositories/redis_call_state.py` | `set_result()`: added keyword-only `cause: int \| None = None` param, stores in Redis JSON blob, logs cause. `get_state()` and `get_batch_states()`: read `cause` from data dict, pass to `ContactState` constructor |
| `call_bot/features/trainee/templates/contact_card.py` | **Text changes:** `call_result_no_answer()` → "📵 Не берёт трубку", `call_result_busy()` → "📵 Занято" (was 📞), `call_result_fail()` → "⚠️ Временный сбой сети" (FAIL,41), `call_result_nomoney()` → "🛑 Пополните баланс" (was ⚠️), `call_error_no_sip()` → "🛑" (was ⚠️). **New method:** `call_result_dead_number()` → "❌ Номер не существует" (FAIL,1). **Dispatch refactor:** `call_result_text(state, seconds_talk, cause)` uses `_RESULT_BY_COMBO` dict lookup instead of if-elif chain. `cause: int` is now required. Removed dead `btn_reset_waiting()` |
| `call_bot/features/trainee/render.py` | Added `_NO_CALL_COMBOS` frozenset: `{("ANSWER",16), ("FAIL",1), ("NOMONEY",16)}`. Added `_show_call_after_result(state, cause)` helper. DONE states section: passes `cause=state.cause` to `call_result_text()`, uses `_show_call_after_result()` for `show_call`. ERROR states: `SIP_NOT_FOUND` now hides call button (added to no-call tuple alongside `WRONG_PHONE`). Removed unused `type: ignore[call-arg]` comment |
| `call_bot/api/routes/unitalk.py` | Added `_KNOWN_COMBOS` frozenset (7 combos). Extracts `cause = payload.call.cause`, passes to `set_result(cause=cause)`. Logs `unknown_call_combo` error for unknown `(state, cause)` combos (when cause is not None). Added `cause` to `webhook_call_end` log line |
| `docs/call/system/sip-cause-codes.md` | Updated spec with final implementation details |
| `docs/call/trainee/call-refresh.md` | Rewritten: 🔄 button only in CALLING state, removed NOMONEY unlock flow (Флоу Е), simplified to 5 flows (A–Д) |
| `.claude/rules/unitalk-api.md` | Call states table: added `cause` column, split FAIL into two rows (41=network, 1=dead number), added BUSYOUT row |
| `.claude/rules/project-structure.md` | `enums.py` description: added `SipCause` |
| `.claude/rules/development-plan.md` | Phase 58 marked complete. Removed "minimal cycle". Post-implementation full cycle made MANDATORY in Workflow |
| `CLAUDE.md` | Removed "Minimal cycle" section — always full cycle now |
### How It Works
**Composite key dispatch (templates):**
1. Webhook sends `CALL_END` with `state="NOANSWER"`, `cause=16`
2. `set_result()` stores both in Redis JSON blob
3. Card renders → `call_result_text("NOANSWER", 0, cause=16)`
4. Looks up `("NOANSWER", 16)` in `_RESULT_BY_COMBO` → calls `call_result_no_answer()`
5. Returns "📵 Не берёт трубку"
6. Unknown combo → fallback `call_result_unknown()` + `logger.error("unknown_call_combo")`
**show_call logic:**
1. `_show_call_after_result("NOMONEY", 16)` → checks `_NO_CALL_COMBOS` → `("NOMONEY", 16)` found → `False`
2. `_show_call_after_result("NOANSWER", 16)` → not in set → `True` (can retry)
3. Pre-call errors: `SIP_NOT_FOUND` now also hides call button (🛑 category = manager must fix)
**Icon categories:**
| Icon | Meaning | show_call |
|------|---------|-----------|
| ✅ | Answered | False |
| 📵 | Not reached, number OK | True |
| ⚠️ | System problem | True |
| 🛑 | Requires intervention | False |
| ❌ | Dead number | False |
### Test Results
- 1195 passed (3 pre-existing smoke test failures excluded)
- New tests: 8 enum (SipCause), 5 unitalk model (cause), 5 ContactState (cause), 5 Redis (cause), 8 template composite dispatch, 4 icon changes, 8 render show_call parametrized, 2 pre-call error, 5 webhook cause/combos
- Updated: 6 render tests (added cause), 5 template tests (icon + cause), 1 webhook test (cause kwarg), 3 scenario tests (icon + show_call)
- Ruff clean, mypy clean (3 pre-existing warnings)
- Manual mutation analysis: all mutations caught except 1 equivalent mutant (BUSYOUT → same function as fallback)
- Commits: 79399d9..89bfba4 (9 commits)

## Phase 59: Call Refresh 🔄 (72dee2e..378ec3a)
**Date:** 2026-03-29
**Goal:** Add 🔄 button in CALLING state for manual call status check when webhook is lost. Return show_call=True for NOMONEY/SIP_NOT_FOUND (preserve batch progress).
### Created Files
| File | Purpose |
|------|---------|
| `tests/call_bot/features/trainee/test_card_refresh.py` | 5 unit tests for on_refresh handler (too_early, result_found, call_lost, still_calling, api_error) |
### Changed Files
| File | What changed |
|------|-------------|
| `call_bot/services/protocols.py` | Re-added `CallHistoryReader` protocol (removed in Phase 55, needed for refresh) |
| `call_bot/providers/unitalk.py` | Added `CallHistoryReader` to `AnyOf[UnitalkService, CallInitiator, CallHistoryReader]` |
| `call_bot/features/trainee/templates/contact_card.py` | Added 4 templates: `btn_refresh()` "🔄 Обновить", `refresh_too_early()`, `refresh_still_calling()`, `refresh_api_error()` |
| `call_bot/features/trainee/render.py` | Added 🔄 button in `build_card_keyboard()` when `is_calling=True`. Removed `("NOMONEY", 16)` from `_NO_CALL_COMBOS`. Removed `SIP_NOT_FOUND` from error no-call tuple |
| `call_bot/features/trainee/handlers/card.py` | Added `on_refresh()` handler: 15sec cooldown, Unitalk History API query, client-side phone filter (`phone.lstrip("+")`), ±1h timezone safety margin, 3 outcomes (set_result/clear_calling/popup) |
| `call_bot/features/trainee/callbacks.py` | Updated docstring: added "refresh" to action list |
| `docs/call/trainee/call.md` | CALLING: added 🔄 button. NOMONEY: show_call=True. SIP_NOT_FOUND: show_call=True |
### How It Works
1. Trainee clicks 📞 → card enters CALLING with 🔄 button
2. Webhook arrives → card re-renders with result, 🔄 disappears
3. Webhook lost → trainee clicks 🔄 after 15 sec
4. Handler queries Unitalk History API (±1h window, `exactPhone` broken → client-side filter by `phone.lstrip("+") in entry.to`)
5. Result found → `set_result()` → card re-renders DONE
6. Still calling → popup "Звонок ещё идёт"
7. Call lost (empty history) → `clear_calling()` → card re-renders INITIAL
8. API error → popup "Ошибка на стороне телефонии"
### Key Discoveries
- **`exactPhone` does NOT filter** — Unitalk API ignores this parameter, returns all calls. Filtering done in code
- **Phone format mismatch** — DB stores E.164 (`+998...`), Unitalk returns `998...`. Fixed with `lstrip("+")`
- **Timezone unknown** — Unitalk docs don't specify. Using ±1h safety margin
### Test Results
- 1210 passed (3 pre-existing smoke test failures excluded)
- New: 5 refresh templates, 2 refresh keyboard, 3 show_call changes, 5 handler unit tests
- Updated: 5 render tests (NOMONEY/SIP_NOT_FOUND flipped), 1 scenario test (SIP_NOT_FOUND shows call)
- Ruff clean, mypy clean (3 pre-existing), complexity A (3.5)
- Commits: 72dee2e..378ec3a

## Phase 60: Batch Distribution (515f73d..efc9034)
**Date:** 2026-03-30
**Goal:** Atomic contact assignment via `FOR UPDATE SKIP LOCKED` — no cross-trainee overlap. Status lifecycle in DB (`new` → `assigned` → `called`). NOMONEY treated as system error (not called, blue button).
### SQL Migration
`db/migrations/call_bot/013_batch_distribution.sql` + `supabase/migrations/20260330111717_batch_distribution.sql`:
- 3 columns: `assigned_to bigint`, `assigned_at timestamptz`, `last_call_status text`
- CHECK constraint: `status IN ('new', 'assigned', 'called')` (removed `not_reached`)
- Partial index: `idx_contacts_assigned_to ON (assigned_to) WHERE status = 'assigned'`
- Composite index: `idx_contacts_status_id ON (status, id)`
- RPC function: `call_bot.assign_batch(p_telegram_id, p_count, p_after_id)` — `FOR UPDATE SKIP LOCKED` + `SET search_path = call_bot, public`
Applied to both test (`plpqbgemyfpusdkcttjp`) and prod (`fwpjgiqcytjurpjjhdzx`) via `supabase db push --linked`
### Created Files
| File | Purpose |
|------|---------|
| `db/migrations/call_bot/013_batch_distribution.sql` | SQL migration (documentation copy) |
| `supabase/migrations/20260330111717_batch_distribution.sql` | Supabase CLI migration (applied) |
| `docs/plans/2026-03-30-phase60-batch-distribution.md` | Implementation plan — 10 tasks |
| `tests/call_bot/features/trainee/test_start_handler.py` | /start handler tests (reconcile_and_release) |
| `tests/call_bot/features/trainee/test_card_refresh.py` | Refresh handler tests (mark_called + NOMONEY skip) |
### Changed Files
| File | What changed |
|------|-------------|
| `call_bot/models/enums.py` | Added `ContactStatus(StrEnum)`: NEW, ASSIGNED, CALLED |
| `call_bot/models/contact.py` | Added `assigned_to: int \| None`, `assigned_at: datetime \| None`, `last_call_status: str \| None` |
| `call_bot/repositories/contact_repo.py` | Added `assign_batch(telegram_id, count, after_id)` via RPC, `mark_called(contact_id, status)`, `mark_called_batch(updates)`, `get_assigned_ids(telegram_id)`, `release_assigned(telegram_id)`. Removed `get_batch_after()` |
| `call_bot/repositories/protocols.py` | Updated `ContactBatchReader` (assign_batch replaces get_batch_after). Added `ContactCallMarker` (mark_called + mark_called_batch), `ContactAssignmentFetcher` (get_assigned_ids), `ContactAssignmentReleaser` (release_assigned) |
| `call_bot/services/batch_service.py` | Rewritten with 5 deps. `get_batch(telegram_id, last_contact_id)` calls RPC with wrap-around. `reconcile_and_release(telegram_id)`: get_batch_states (single hmget) → mark_called_batch (exclude NOMONEY) + release_assigned (parallel via TaskGroup). `calc_start_position()` kept |
| `call_bot/services/protocols.py` | `BatchFetcher`: added `telegram_id` to `get_batch`, added `reconcile_and_release` |
| `call_bot/providers/contact.py` | REQUEST: added 3 new protocols to AnyOf. APP: added `ContactCallMarker` alongside `ContactByIdReader` |
| `call_bot/providers/batch.py` | 5 deps instead of 1 (reader, call_marker, assignment_releaser, assignment_fetcher, call_state) |
| `call_bot/features/trainee/handlers/start.py` | Added `BatchFetcher` dep. Calls `reconcile_and_release(telegram_id)` before `reset_keep_cursor` |
| `call_bot/features/trainee/handlers/batch.py` | `get_batch` calls now pass `telegram_id=telegram_id` |
| `call_bot/features/trainee/handlers/card.py` | `on_call`: WRONG_PHONE → `mark_called("WRONG_PHONE")`. `on_refresh`: result found → `mark_called(contact_id, final.state)`, skip NOMONEY |
| `call_bot/api/routes/unitalk.py` | Added `ContactCallMarker` dep. After `set_result` → `mark_called(contact_id, state)`, skip NOMONEY |
| `call_bot/features/trainee/render.py` | `_is_processed()`: NOMONEY → False. `contact_button_style()`: NOMONEY → "primary" (blue) |
| `call_bot/features/trainee/templates/contact_card.py` | BUSY icon: `📵` → `☎️` |
| `tests/strategies.py` | `statuses`: `["new", "called", "not_reached"]` → `["new", "assigned", "called"]` |
| `.claude/rules/database.md` | Added migration rules: Supabase CLI workflow, always test+prod, `SET search_path` |
| `.claude/rules/development-plan.md` | Added rule: spec files = business logic, update after each phase |
| `.claude/rules/handlers.md` | Added rules 17-20: reconcile, telegram_id, mark_called, NOMONEY skip |
| `.claude/rules/project-structure.md` | Updated repo/service/provider/protocol descriptions |
| `docs/call/system/sip-cause-codes.md` | Rewritten as business logic spec (called/processed/color for each result) |
| `docs/call/trainee/batch-distribution.md` | Rewritten as business logic spec (implemented, not "planned") |
| `docs/call/trainee/call.md` | Updated: mark_called flows, NOMONEY blue, BUSY ☎️ icon, batch distribution section |
### How It Works
**Batch assignment:**
1. Trainee clicks "Понятно" / "Новый список"
2. `BatchService.get_batch(telegram_id, last_contact_id)` → `assign_batch()` RPC
3. Postgres: `SELECT ... WHERE status='new' AND id > after_id FOR UPDATE SKIP LOCKED` → `UPDATE SET status='assigned'`
4. Two trainees simultaneously → each gets different 10 (SKIP LOCKED)
5. `last_contact_id` saved in Redis for next batch cursor
**Mark called:**
- Webhook (non-NOMONEY): `mark_called(contact_id, state)` → `status=called` in DB
- Refresh result (non-NOMONEY): same
- WRONG_PHONE: `mark_called(contact_id, "WRONG_PHONE")`
- NOMONEY/SIP errors: NOT mark_called → stays `assigned`, blue button
**Reconcile on /start:**
1. `get_assigned_ids(telegram_id)` from DB
2. `get_batch_states(telegram_id, ids)` from Redis (single hmget)
3. Contacts with results (except NOMONEY) → `mark_called_batch`
4. `release_assigned(telegram_id)` → remaining back to `new`
5. Steps 3+4 run in parallel via `asyncio.TaskGroup`
### NOMONEY behavior change
| Before Phase 60 | After Phase 60 |
|-----------------|----------------|
| Red button (danger) | **Blue button (primary)** |
| processed = True | **processed = False** |
| called = N/A | **called = False** (stays assigned) |
NOMONEY = system error (no money on Unitalk account), not a contact result. Contact stays `assigned`, button stays blue, "Новый список" won't appear until trainee retries.
### Test Results
- 1269 passed, 0 failed
- New: 12 repo DB tests, 12 batch service unit tests, 3 start handler, 9 refresh handler, 8 _is_processed, 5 webhook mark_called, card mark_called tests, 2 NOMONEY batch format
- Updated: 20+ existing tests (provider DI, mock setup, smoke tests, template icons)
- Ruff clean, mypy clean (pre-existing redis warning only)
- Plan: `docs/plans/2026-03-30-phase60-batch-distribution.md`
- Commits: 515f73d..efc9034 (9 commits)

## Phase 61: Audit Fixes (Phase 60) (5a9bfc1..f7f3619)
**Date:** 2026-03-30
**Goal:** Fix 8 audit issues from Phase 60 — batch SQL optimization, BUSYOUT/FAIL behavior changes, template text corrections, TypedDict→dataclass refactoring, dead code removal, refresh timezone fix.
### SQL Migration
`supabase/migrations/20260330200000_mark_called_batch_rpc.sql` + `db/migrations/call_bot/014_mark_called_batch_rpc.sql`:
- RPC function `call_bot.mark_called_batch(p_ids bigint[], p_statuses text[])` — single `UPDATE ... FROM unnest()` replaces N separate queries
- Array length validation: `RAISE EXCEPTION` if arrays differ in length
- `SET search_path = call_bot, public` (Supabase pooler requirement)
Applied to both test (`plpqbgemyfpusdkcttjp`) and prod (`fwpjgiqcytjurpjjhdzx`) via `supabase db push --linked`
### Created Files
| File | Purpose |
|------|---------|
| `call_bot/models/render_flags.py` | `CardFlags` + `BatchFlags` frozen dataclass (`@dataclass(frozen=True, slots=True)`) — replaces TypedDict in render.py |
| `supabase/migrations/20260330200000_mark_called_batch_rpc.sql` | Supabase CLI migration (applied) |
| `db/migrations/call_bot/014_mark_called_batch_rpc.sql` | Documentation copy |
### Changed Files
| File | What changed |
|------|-------------|
| `call_bot/models/enums.py` | Added `SYSTEM_ERRORS: frozenset[CallResult]` = `{NOMONEY, BUSYOUT}` — single source of truth for system errors |
| `call_bot/features/trainee/render.py` | Removed TypedDict `CardFlags`/`BatchFlags`, imported from `render_flags.py`. Refactored `format_card_text()` to create `CardFlags` per branch (no mutation). Added `("FAIL", 41)` to `_NO_CALL_COMBOS`. `_is_processed()` and `contact_button_style()` use `SYSTEM_ERRORS`. All `.get("key")` / `["key"]` → `.key` attribute access |
| `call_bot/features/trainee/templates/contact_card.py` | FAIL/41: `⚠️ Временный сбой сети` → `❌ Неверный номер / номер не существует`. NOANSWER: `📵 Не берёт трубку` → `📵 Не берёт трубку или недоступен`. Added `call_result_busyout()`: `⚠️ Все линии заняты, попробуйте позже`. Updated `_RESULT_BY_COMBO` |
| `call_bot/api/routes/unitalk.py` | `mark_called` skip: `!= "NOMONEY"` → `not in {"NOMONEY", "BUSYOUT"}`. Added `logger.warning("unitalk_busyout")` |
| `call_bot/services/batch_service.py` | `reconcile_and_release`: `!= CallResult.NOMONEY` → `not in SYSTEM_ERRORS`. Added `_DEFAULT_STATE = ContactState()` shared default |
| `call_bot/features/trainee/handlers/card.py` | Refresh: `!= "NOMONEY"` → `not in {"NOMONEY", "BUSYOUT"}`. Timezone: `UTC` → `ZoneInfo("Europe/Kyiv")`, margin `±1h` → `±5min`. Added `_KYIV` module constant |
| `call_bot/features/trainee/handlers/batch.py` | Removed dead `manager_index is None` guard — `next()` without default (StopIteration if middleware fails = bug, should surface) |
| `call_bot/repositories/contact_repo.py` | `mark_called_batch`: N separate UPDATE queries → single RPC call via `unnest()` |
| `.claude/rules/project-structure.md` | Added `render_flags.py` entry |
| `docs/call/system/sip-cause-codes.md` | FAIL/41 icon `⚠️`→`❌`, 📞→Нет. BUSYOUT: blue, not called, not processed. Added rules 5-6 |
| `docs/call/trainee/call.md` | Result table + buttons table + batch section + webhook flow updated |
| `docs/call/trainee/batch-distribution.md` | BUSYOUT added to system errors alongside NOMONEY everywhere |
### How It Works
**BUSYOUT behavior (new — same as NOMONEY):**
1. Webhook receives BUSYOUT → `set_result()` in Redis
2. `mark_called` **skipped** (system error, not contact result)
3. Card renders: `⚠️ Все линии заняты, попробуйте позже`, button 📞 visible (can retry)
4. Button in batch list: **blue** (primary), not processed
5. Reconcile on /start: BUSYOUT contacts **released** back to `new` (not marked `called`)
**FAIL/41 behavior (changed):**
1. Card renders: `❌ Неверный номер / номер не существует`
2. Button 📞 **hidden** (in `_NO_CALL_COMBOS`) — dead number, no point retrying
3. Button in batch list: **red** (danger), processed, `called=True`
**CardFlags refactoring:**
- `TypedDict` → `@dataclass(frozen=True, slots=True)` in `render_flags.py`
- Each branch of `format_card_text()` creates a new `CardFlags` instance with defaults
- `flags["key"]` → `flags.key` everywhere (30+ lines in tests)
**Timezone fix:**
- Unitalk API uses Europe/Kyiv (UTC+3 summer), confirmed empirically 2026-03-30
- `datetime.fromtimestamp(ts, tz=_KYIV)` + `datetime.now(tz=_KYIV)` + `±5min` margin
### Key Discoveries
- **Unitalk timezone = Europe/Kyiv** — not documented, confirmed by comparing UTC clock (14:31) vs API `date` field (17:31)
- **Unitalk has 12 `state` values** for directCall (from docs): ANSWER, NOANSWER, BUSY, FAIL, NOMONEY, BUSYOUT, CHANUNAVAIL, WRONGDIR, BLOCKED, UNREACHABLE, NOT_EXIST, DIALING. Only first 7 seen in production (866 calls). Unknown states → `CallResult.UNKNOWN` + `logger.error`
- **BUSYOUT** = "все внешние линии заняты" (confirmed by Unitalk docs)
### Test Results
- 1208 passed, 0 failed
- New: 2 BUSYOUT render, 1 FAIL/41 parametrize update, 1 BUSYOUT batch format, 1 BUSYOUT batch service, 1 BUSYOUT webhook skip, 1 BUSYOUT webhook log, 2 refresh mark_called skip (NOMONEY+BUSYOUT), 1 BUSYOUT template direct, 1 NOANSWER expanded text
- Updated: 30+ render tests (dict→attribute), 4 CardFlags constructor tests, 2 template assertion updates, 1 batch service parametrize
- Ruff clean, mypy clean (pre-existing Supabase RPC typing only)
- Mutation analysis: 26 killed, 5 survived (3 fixed with new tests), 4 equivalent
- Plan: `docs/plans/2026-03-30-phase61-audit-fixes.md`
- Commits: 5a9bfc1..f7f3619 (9 commits)

## Phase 64: Google Sheets Disposition Sync (91c94fa)
**Date:** 2026-03-31
**Goal:** After disposition, append a row with contact data + call result to the trainee's personal Google Sheets spreadsheet.
### Created Files
| File | Purpose |
|------|---------|
| `libs/google_sheets/__init__.py` | Re-export GoogleSheetsClient |
| `libs/google_sheets/client.py` | GoogleSheetsClient — gspread + asyncio.to_thread, stamina retry on APIError. APP scope |
| `libs/google_sheets/call_report.py` | `build_row()`, `headers()`, `spreadsheet_title()` — 15-column row from primitives |
| `libs/providers/google_sheets.py` | GoogleSheetsProvider (APP: GoogleSheetsClient, yield) |
| `supabase/migrations/20260331113442_managers_spreadsheet_id.sql` | `ALTER TABLE public.managers ADD COLUMN spreadsheet_id text` |
| `db/migrations/libs/managers_spreadsheet_id.sql` | Documentation copy |
| `docs/call/trainee/sheets-sync.md` | Business rules spec (renamed from call-status-sheets.md) |
| `tests/libs/google_sheets/test_client.py` | GoogleSheetsClient unit tests (mocked gspread) |
| `tests/libs/google_sheets/test_call_report.py` | build_row + headers + spreadsheet_title tests |
### Changed Files
| File | What changed |
|------|-------------|
| `pyproject.toml` | +gspread dependency |
| `libs/config.py` | CallBotConfig: +google_credentials_path, +sheets_manager_email |
| `libs/models/manager.py` | Manager: +spreadsheet_id |
| `libs/repositories/protocols.py` | +ManagerSpreadsheetWriter protocol |
| `libs/repositories/manager_repo.py` | +update_spreadsheet_id() method |
| `libs/providers/manager.py` | +ManagerSpreadsheetWriter to AnyOf |
| `libs/providers/__init__.py` | +GoogleSheetsProvider in get_libs_providers() |
| `call_bot/features/trainee/handlers/disposition.py` | +sheets sync: create spreadsheet (await), append row (fire-and-forget) |
| `tests/call_bot/scenarios/test_manager_flow.py` | +GoogleSheetsClient + ManagerSpreadsheetWriter mocks |
| `tests/libs/providers/test_libs_providers.py` | Updated provider count 3→4, added GoogleSheetsProvider |
### How It Works
**Architecture:** No service layer — `GoogleSheetsClient` (APP scope) + `build_row()` module functions. Handler resolves all data while REQUEST scope alive, passes primitives to task.
**Key patterns:**
- **Create = await** — spreadsheet creation + sharing + header setup runs in handler (one-time, needs REQUEST-scoped ManagerSpreadsheetWriter)
- **Append = fire-and-forget** — `asyncio.create_task(sheets.append_row(...))` with `_pending: set[Task]` for GC protection
- **Row built from primitives** — handler calls `DispositionTemplates.selected_text()` and `ContactCardTemplates.call_result_text()`, passes ready strings to `build_row()`. `call_report.py` in libs/ never imports call_bot/
- **gspread sync → async** — every gspread call via `asyncio.to_thread()`. `setup_header` batches 3 calls in single `to_thread`
- **Specific exceptions** — `(ConnectionError, TimeoutError, gspread.exceptions.APIError)`, never bare Exception
- **No email → popup** — `callback.answer("Нет email", show_alert=True)` + `logger.error("sheets_no_email")` → TelegramErrorHandler sends to topic
### Rules Updated
| File | Change |
|------|--------|
| `.claude/rules/project-structure.md` | Added libs/google_sheets/, libs/providers/google_sheets.py, tests/libs/google_sheets/ |
| `.claude/rules/dependency-injection.md` | Updated provider assembly: 7 protocols, +GoogleSheetsProvider |
| `.claude/rules/handlers.md` | Added rule #21: disposition sheets sync pattern |
### Migration
Applied to both test (plpqbgemyfpusdkcttjp) and prod (fwpjgiqcytjurpjjhdzx).
### Test Results
- 1392 passed, 0 failed
- New: 4 GoogleSheetsClient tests, 8 call_report tests
- Updated: 2 libs provider tests (count + types), scenario test MockHolder + MockProvider
- Ruff clean, mypy clean
- Plan: `docs/plans/2026-03-31-phase64-google-sheets.md`
- Commit: 91c94fa

## Phase 66: Architecture Refactoring (e3bde91..03d2b44)
**Date:** 2026-03-31
**Goal:** Extract business logic from fat handlers into services, split render.py, apply performance and error handling fixes — pure refactoring, no behavior changes.
### New Files
| File | Purpose |
|------|---------|
| `call_bot/services/call_service.py` | CallService: call() + refresh() — extracted from card.py handlers |
| `call_bot/services/sheets_report_service.py` | SheetsReportService: report() — extracted from disposition.py |
| `call_bot/models/refresh_result.py` | RefreshResult frozen dataclass — refresh() return type |
| `call_bot/providers/call_service.py` | CallServiceProvider (REQUEST: CallService → ContactCaller + CallHistoryRefresher) |
| `call_bot/providers/sheets_report.py` | SheetsReportProvider (REQUEST: SheetsReportService → DispositionReporter) |
| `call_bot/features/trainee/render_card.py` | Card rendering (from render.py) |
| `call_bot/features/trainee/render_batch.py` | Batch rendering (from render.py) |
### Changed Files
| File | What changed |
|------|-------------|
| `call_bot/features/trainee/handlers/card.py` | on_call 8→3 deps, on_refresh 5→3 deps, deleted on_call_impl(), session→trainee_session |
| `call_bot/features/trainee/handlers/disposition.py` | 7→4 deps, sheets sync moved to SheetsReportService, session→trainee_session |
| `call_bot/features/trainee/handlers/batch.py` | session→trainee_session, import render_batch |
| `call_bot/features/trainee/handlers/start.py` | session→trainee_session |
| `call_bot/features/trainee/handlers/onboarding.py` | session→trainee_session |
| `call_bot/models/enums.py` | +CallError (moved from errors.py) |
| `call_bot/errors.py` | -CallError, +NoEmailError, WrongPhoneError PII removed |
| `call_bot/models/contact_trash.py` | cesarean_count: str→CesareanCount |
| `call_bot/services/protocols.py` | +ContactCaller, +CallHistoryRefresher, +DispositionReporter |
| `call_bot/services/trainee_card_service.py` | 3 sequential awaits → TaskGroup |
| `libs/google_sheets/client.py` | Spreadsheet cache (_get_spreadsheet) |
| `libs/middleware/feature/manager_access.py` | +_allowed TTLCache (60s) for Message |
| `libs/middleware/feature/topic_access.py` | +_allowed TTLCache (60s) |
| `libs/middleware/dispatcher/lang.py` | logger.info → logger.debug |
| `libs/common/schedule_delete.py` | name= on create_task |
| `libs/common/telegram_error_handler.py` | name= on create_task |
| `libs/ocr/textract_service.py` | Removed log before raise |
| `libs/ocr/gemini_service.py` | except Exception → except genai_errors.APIError |
| `call_bot/api/routes/unitalk.py` | Redis fail: 200→500 |
| `main.py` | uvloop.run() + eager_task_factory |
### Deleted Files
| File | Why |
|------|-----|
| `call_bot/features/trainee/render.py` | Split into render_card.py + render_batch.py |
### Key Decisions
- CallService owns both call() and refresh() — same deps (call_state, call_marker), same aggregate
- SheetsReportService imports from templates (presentation→service dep) — templates are pure string factories, acceptable tradeoff
- _allowed TTLCache only for Message in ManagerAccessMiddleware (CBQ already skips DB)
- Gemini SDK uses google.genai.errors.APIError, not google.api_core.exceptions
### Migration
`supabase/migrations/20260331194137_apply_disposition_single_update.sql` — single UPDATE instead of two. NOT YET APPLIED.
### Test Results
- 1415 passed, 0 failed
- New: 19 CallService tests, 5 SheetsReportService tests
- Ruff clean (Phase 66 files)
- Plan: `docs/plans/2026-03-31-phase66-implementation-plan.md`
- Commits: e3bde91..03d2b44
