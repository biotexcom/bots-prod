# main.py Patterns
## Boot order (CRITICAL)
1. `get_settings()` FIRST — `libs.config.get_settings()` reads `.env` file via Pydantic-settings, `os.getenv` alone won't find `.env`-only vars
2. `setup_logging(json_logs=not settings.debug)` — uses parsed settings for correct dev/prod mode
3. `sentry_sdk.init()` — conditional on `settings.sentry_dsn` (empty = disabled). Both bot `main.py` and `call_bot/api/main.py`
4. `make_async_container()` → resolve `RedisStorage`, `Bot`
5. `create_dp()` → `setup_dishka()` — order critical, create_dp is plain factory NOT in Dishka
6. `LifecycleManager` — register prod hooks always, dev hooks under `if settings.debug:`
7. `dp.startup.register(lambda: lifecycle.startup(bot, settings))`
## Shutdown (CRITICAL)
- `finally` block: resilient loop — each step (`container.close()`, `bot.session.close()`) in own try/except to ensure all run
- `LifecycleManager.shutdown()` runs hooks in LIFO order, catches errors per-hook
## Webhook API (separate process)
- Webhook API is a separate FastAPI process: `call_bot/api/main.py`
- Run via `uvicorn call_bot.api.main:create_app --factory`
- Bot process does polling only — no webhook server
- Both share Redis + Supabase via separate connections
## Dev hooks
- Lazy import: `from call_bot.dev.hooks import ...` inside `if settings.debug:`
- Not loaded in production — zero overhead
## Non-Dishka components
- `create_dp()` is plain factory, NOT in Dishka (circular bootstrap)
