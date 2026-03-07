# Development Plan — Status Tracker
## Rule: Phase ↔ Rules sync (MANDATORY)
When adding a new phase, specify which `.claude/rules/*.md` and `CLAUDE.md` sections need updating after implementation. List exact files and what changes. This ensures rules always match the current code.
## Current Phase: 32
Source: `call-bot-architecture-plan.md`.
Full phase history: `git log --oneline`. Completed phases: 17–31.
## Phase 31 (done) — Lifecycle hooks + main.py refactor
**Goal:** Extract startup/shutdown logic from `main.py` closures into lifecycle hooks. Separate prod/dev hooks. Fix `bot.session.close()` leak, logging order, Redis key isolation.
**Scope:**
### A. `call_bot/lifecycle.py` — base infrastructure
- `LifecycleHook` base class: `on_startup(bot, settings)`, `on_shutdown(bot, settings)` — async no-ops by default
- `LifecycleManager`: `register(hook)`, `startup(bot, settings)` runs hooks in order, `shutdown(bot, settings)` runs in **reversed** order (LIFO)
- ~30 lines, no dependencies on features — reusable across projects
### B. `call_bot/prod/hooks.py` — always-run hooks
- `BotInfoHook` — `on_startup`: calls existing `setup_bot_info(bot)`. No shutdown
- `MenuMessageHook` — `on_startup`: calls existing `provide_menu(bot)`, stores `_msg_id`. `on_shutdown`: deletes menu message with `suppress(TelegramAPIError)`. Replaces `nonlocal menu_msg_id`
- `call_bot/prod/__init__.py` — empty
### C. `call_bot/dev/hooks.py` — dev-only hooks (lazy import in main.py)
- `DevRedisHook(storage)` — `on_startup`: `flushdb()`. `on_shutdown`: `flushdb()`. Cleans FSM state for fresh dev sessions
- `DevSeedHook(container, seeds)` — `on_startup`: `container.get(DevLoadService)` → `seed_managers()`. `on_shutdown`: `bootstrap.cleanup()`. Uses existing `DevLoadService` (unchanged)
- `NgrokHook` — `on_startup`: `start_tunnel(...)`. `on_shutdown`: `stop_tunnel()`. Calls existing functions from `ngrok_tunnel.py`
- `call_bot/dev/__init__.py` — empty
- Dev hooks only imported under `if settings.debug:` — lazy import, not loaded in prod
### D. `config.py` — simplify env file selection
- Remove `IS_TEST_MODE` and `_ENV_FILE` module-level variables
- `Settings.model_config` uses `env_file=".env"` as default (prod)
- `get_settings()`: `if os.getenv("ENV") == "test"` → `Settings(_env_file=BASE_DIR / ".env.test")`, else `Settings()`
- `.env.test` has `DEBUG=true` → `settings.debug == True` automatically
- One env var `ENV=test` at launch → one behavior (test DB + dev hooks)
### E. `main.py` rewrite
- Remove `_on_startup`/`_on_shutdown` closures, `nonlocal`, `bootstrap` variable
- Use `LifecycleManager` with registered hooks
- Fix: `setup_logging()` BEFORE `get_settings()` (config parse errors go through structlog)
- Fix: `await bot.session.close()` in `finally` block (prevents "Unclosed client session" warning)
- Fix: `DefaultKeyBuilder(with_bot_id=True)` in `StorageProvider` — Redis key namespace per bot
- `create_dp()` stays as-is (plain factory, not Dishka)
### F. Tests
- Unit: `LifecycleManager` — startup order, shutdown reversed order, empty manager
- Unit: `MenuMessageHook` — stores msg_id on startup, deletes on shutdown, handles None msg_id
- Unit: `DevRedisHook` — calls flushdb on startup and shutdown
- Unit: `DevSeedHook` — calls seed_managers on startup, cleanup on shutdown
- Integration: `test_main.py` — update existing tests if imports changed
### Rules to update after Phase 31
- `project-structure.md` — add `call_bot/lifecycle.py`, `call_bot/prod/hooks.py`, `call_bot/dev/hooks.py`
- CREATE `.claude/rules/main.md` — document main.py patterns:
  - `setup_logging()` first, before `get_settings()`
  - Bootstrap order: `create_dp()` → `setup_dialogs()` → `setup_dishka()` (order critical)
  - `LifecycleManager` for startup/shutdown — prod hooks always, dev hooks under `if settings.debug:`
  - `finally` block: `container.close()` + `webhook_runner.cleanup()` + `bot.session.close()`
  - `create_dp()` is plain factory, NOT in Dishka (circular bootstrap)
  - `BgManagerFactory` stays in `app["bg_factory"]`, NOT in Dishka (webhook is aiohttp, not aiogram DI)
- `dependency-injection.md` — add `with_bot_id=True` in StorageProvider note
## Phase 32 (draft) — Error hierarchy refactoring + except audit
**Goal:** Add `UserError` / `InfraError` intermediate classes to exception hierarchy. Audit all `except` blocks to follow the error matrix. Fix `get_passport.py` (`_notify_error_topic` → `raise`).
**Error matrix:**
| Notify owner? | User continues? | Handler pattern |
|---|---|---|
| No | Yes | `except SpecificError: reply → return` |
| Yes | No | Don't catch — middleware handles |
| Yes | Yes | `except SpecificError: reply → raise` |
**Scope:**
### A. `call_bot/errors.py` — add intermediate classes
```
CallBotError
├── UserError (user mistake — reply → return)
│   ├── OcrExtractionError (libs/ocr/errors.py)
│   ├── WrongPhoneError
│   ├── BatchExhaustedError
│   └── ImportValidationError
├── InfraError (external service down — reply → raise)
│   ├── OcrApiError (libs/ocr/errors.py)
│   └── UnitalkError → SipNotFoundError, SipNotReadyError
└── ContactNotFoundError
```
- `UserError(CallBotError)` — base for user-caused errors, handler catches specific child + `reply → return`
- `InfraError(CallBotError)` — base for infra failures, handler catches specific child + `reply → raise`
- Each handler still catches **specific child**, not the base class — each error has its own user-facing message
### B. Audit all `except` blocks
- `get_passport.py` — remove `_notify_error_topic()`, `traceback`, `contextlib` imports. `OcrApiError`: `reply → raise`. `OcrExtractionError`: `reply → return` (unchanged). Remove `settings` param from handlers
- `contact_card.py` — audit SIP error handling (`on_call_impl`), ensure `InfraError` children are re-raised
- All other handlers — verify each `except` follows the matrix
### C. Update `libs/ocr/errors.py`
- `OcrExtractionError(UserError)` instead of `OcrError(CallBotError)`
- `OcrApiError(InfraError)` instead of `OcrError(CallBotError)`
- Remove `OcrError` intermediate class (no longer needed)
### D. Logging audit — add structlog where missing
- Repositories: log entry/exit on each method (`log.info("contact_fetched", count=...)`, `log.info("manager_upserted", telegram_id=...)`)
- Services: log business operations (`log.info("batch_fetched", size=...)`, `log.info("import_completed", total=...)`)
- Handlers: log user actions at boundaries (`log.info("call_initiated", contact_id=...)`, `log.info("csv_uploaded")`)
- No PII (rule: only `contact_id`, `user_id`, `deal_id`). No logging inside tight loops. Log at boundaries only
- Skip files that already have adequate logging
### Rules to update after Phase 32
- `error-handling.md` — add error matrix rule, document `UserError`/`InfraError` pattern
- `project-structure.md` — update `errors.py` description
## Plan Quality Checklist (MANDATORY)
Before writing any implementation plan (`docs/plans/`), read these global skills FIRST:
- `~/.claude/skills/python-design-patterns/SKILL.md` — patterns, SOLID, no God classes, no unnecessary abstractions
- `~/.claude/skills/python-performance/SKILL.md` — optimal data structures, no O(n²), lazy vs eager, caching
- `~/.claude/skills/supabase-postgres-best-practices/SKILL.md` — indexes on WHERE/JOIN/FK, data types, N+1, keyset pagination
Then write the plan applying this knowledge. Skipping is **not allowed**.
## Workflow
- One phase = one clean session
- Plan checklist BEFORE writing code (see above)
- Full cycle after phase: /lint → /test → /test-quality → /audit → /commit → /progress
- Minimal cycle for small fixes: /lint → /test → /commit
- Do NOT start the next phase without /clear — stale context causes mistakes
