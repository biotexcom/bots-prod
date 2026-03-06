# Development Plan — Status Tracker
## Rule: Phase ↔ Rules sync (MANDATORY)
When adding a new phase, specify which `.claude/rules/*.md` and `CLAUDE.md` sections need updating after implementation. List exact files and what changes. This ensures rules always match the current code.
## Current Phase: 30
Source: `call-bot-architecture-plan.md`.
Full phase history: `git log --oneline`. Completed phases: 17–29.
## Phase 29 (done: aa20f6b) — App extraction + two entry points
**Goal:** Extract bot assembly from `main.py` into `call_bot/app/`. Two entry points: `main.py` (prod) and `main_dev.py` (dev). Zero business logic in main files — pure constructor/wiring. Prepares for future monorepo (visa-bot adds its own `app/` + entry in main).
**Scope:**
### A. Create `call_bot/app/` package
Extract from current `main.py` into separate files:
- `call_bot/app/__init__.py` — re-export all public functions for `import call_bot.app as call_app`
- `call_bot/app/dispatcher.py` — `create_dispatcher(storage: BaseStorage) -> Dispatcher` (middleware + routers). Moved from `main.create_dp`
- `call_bot/app/bot.py` — `create_bot(settings: Settings) -> Bot` (token + DefaultBotProperties)
- `call_bot/app/container.py` — `create_container() -> AsyncContainer` (make_async_container + get_all_providers)
- `call_bot/app/prod.py` — prod lifecycle:
  - `on_startup(bot) -> int | None` — calls `provide_menu(bot)` + `_setup_bot_info(bot)`, returns menu_msg_id
  - `on_shutdown(container, storage)` — `container.close()` + `storage.close()`
  - `_setup_bot_info(bot)` — moved from `main._setup_bot_info` (set_my_name, set_my_description, delete_my_commands)
- `call_bot/app/dev.py` — dev-only lifecycle:
  - `DevState` — `@dataclass(frozen=True, slots=True)` holding `bootstrap: DevLoadService | None` and `seeds: list[ManagerSeed]`
  - `_build_manager_seeds(settings) -> list[ManagerSeed]` — moved from `main._build_manager_seeds`
  - `dev_on_startup(bot, container, storage, settings) -> DevState` — flushdb, seed_managers, start_tunnel
  - `dev_on_shutdown(bot, state, storage, settings, menu_msg_id)` — cleanup seeds, flushdb, stop_tunnel, delete menu message
- `call_bot/webhook/` — stays as is, not moved (server.py, models.py, unitalk.py)
### B. Two entry points — no `Settings.environment`, entry point IS the environment
**`main.py`** (prod) — no dev imports, no seeds, no ngrok, `json_logs=True`:
```python
import call_bot.app as call_app
async def main() -> None:
    settings = get_settings()
    setup_logging(json_logs=True)
    storage = RedisStorage.from_url(settings.redis_url, key_builder=DefaultKeyBuilder(with_destiny=True))
    bot = call_app.create_bot(settings)
    dp = call_app.create_dispatcher(storage)
    container = call_app.create_container()
    setup_dishka(container, dp, auto_inject=True)
    bg_factory = setup_dialogs(dp)
    # webhook server
    result_store = await container.get(WebhookResultWriter)
    webhook_app = create_webhook_app(webhook_secret=settings.unitalk_webhook_secret, bot=bot, bg_factory=bg_factory, result_store=result_store)
    webhook_runner = await run_webhook_server(webhook_app, port=settings.webhook_port)
    # lifecycle — prod only
    dp.startup.register(lambda: call_app.on_startup(bot))
    dp.shutdown.register(lambda: call_app.on_shutdown(container, storage))
    try:
        await dp.start_polling(bot)
    finally:
        await webhook_runner.cleanup()
```
**`main_dev.py`** (dev) — adds seeds, flushdb, ngrok, menu cleanup, `json_logs=False`:
```python
import call_bot.app as call_app
from call_bot.app.dev import dev_on_startup, dev_on_shutdown, DevState
async def main() -> None:
    settings = get_settings()
    setup_logging(json_logs=False)
    storage = RedisStorage.from_url(settings.redis_url, key_builder=DefaultKeyBuilder(with_destiny=True))
    bot = call_app.create_bot(settings)
    dp = call_app.create_dispatcher(storage)
    container = call_app.create_container()
    setup_dishka(container, dp, auto_inject=True)
    bg_factory = setup_dialogs(dp)
    # webhook server (same as prod)
    result_store = await container.get(WebhookResultWriter)
    webhook_app = create_webhook_app(webhook_secret=settings.unitalk_webhook_secret, bot=bot, bg_factory=bg_factory, result_store=result_store)
    webhook_runner = await run_webhook_server(webhook_app, port=settings.webhook_port)
    # state shared between startup and shutdown
    dev_state: DevState | None = None
    menu_msg_id: int | None = None
    async def _startup() -> None:
        nonlocal dev_state, menu_msg_id
        dev_state = await dev_on_startup(bot, container, storage, settings)
        menu_msg_id = await call_app.on_startup(bot)
    async def _shutdown() -> None:
        if dev_state:
            await dev_on_shutdown(bot, dev_state, storage, settings, menu_msg_id)
        await call_app.on_shutdown(container, storage)
    dp.startup.register(_startup)
    dp.shutdown.register(_shutdown)
    try:
        await dp.start_polling(bot)
    finally:
        await webhook_runner.cleanup()
```
### C. Update tests
Tests currently import `from main import create_dp`. Update to `from call_bot.app import create_dispatcher`:
- `tests/test_main.py`
- `tests/test_integration_smoke.py`
- `tests/scenarios/test_manager_flow.py`
### D. Future monorepo integration
When visa-bot arrives, `main.py` becomes:
```python
call_dp = call_app.create_dispatcher(settings)
call_bot = call_app.create_bot(settings)
visa_dp = visa_app.create_dispatcher(settings)
visa_bot = visa_app.create_bot(settings)
await asyncio.gather(
    call_dp.start_polling(call_bot),
    visa_dp.start_polling(visa_bot),
)
```
Add project = add 4 lines. Remove project = remove 4 lines.
### Rules to update after Phase 29
- `project-structure.md` — add `app/` package, update `main.py` description, add `main_dev.py`
- `CLAUDE.md` — document two entry points (`main.py` prod, `main_dev.py` dev)
- `dependency-injection.md` — composition root in main files, container creation in `app/container.py`
- `handlers.md` #8 — update `create_dp()` reference to `create_dispatcher()`
- `testing.md` — update import path for `create_dispatcher`
## Phase 30 (draft) — Per-user i18n via Telegram language_code
**Goal:** Show texts in user's language (ru/uz) automatically via `language_code` from Telegram, instead of global `bot_lang`.
**Scope:**
### A. ContextVar in `i18n.py`
- Replace `get_settings().bot_lang` with `ContextVar[str]` with default `"ru"`
- `_t()` reads from `ContextVar` instead of Settings
- `_plural()` — selects `_plural_ru` / `_plural_uz` by current language
- Delete `bot_lang` from `Settings` (no longer needed)
### B. LangMiddleware
- `call_bot/middleware/lang.py` — `LangMiddleware(BaseMiddleware)`
- Reads `event.from_user.language_code`, sets `_lang_var.set("uz" if code.startswith("uz") else "ru")`
- Registration: `dp.message.outer_middleware()` + `dp.callback_query.outer_middleware()` — global on dispatcher
- Add to `get_global_middleware()` list
### C. Update templates
- Verify all `_t()` calls work with ContextVar
- Topic templates (Russian-only) — not affected
### D. Tests
- Unit: `_t()` returns correct text by ContextVar value
- Unit: LangMiddleware sets correct language by `language_code`
- Integration: handler receives text in user's language
### Rules to update after Phase 30
- `project-structure.md` — add `middleware/lang.py`
- `middleware.md` — document LangMiddleware
- `templates.md` — update: language determined per-user, not globally
- `CLAUDE.md` — remove `bot_lang` from Settings description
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
