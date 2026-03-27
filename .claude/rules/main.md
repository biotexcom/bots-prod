# main.py Patterns
## Boot order (CRITICAL)
1. `get_settings()` FIRST — `libs.config.get_settings()` reads `.env` file via Pydantic-settings
2. `setup_logging(json_logs=not settings.debug)` — uses parsed settings for correct dev/prod mode
3. `make_async_container()` → resolve `RedisStorage`, `Bot`
4. `setup_telegram_error_handler(bot, ...)` — attaches ERROR+ logging handler to root logger
5. `create_dp()` → `dp["dishka_container"] = container` → `setup_dishka()`
6. `register_redis_hook_globally(dp, storage)` — conditional on `settings.debug`, lazy import. Seed hooks moved to trainee feature `setup()`
7. `dp.start_polling(bot)` — triggers `emit_startup()` recursively through all routers
## Shutdown (CRITICAL)
- `finally` block: resilient loop — each step (`container.close()`, `bot.session.close()`) in own try/except to ensure all run
## Feature lifecycle (router.startup / router.shutdown)
- Each feature registers own startup/shutdown in `setup()` via `@router.startup()` / `@router.shutdown()`
- aiogram calls `emit_startup()` recursively through router tree at `start_polling()`
- Dishka container available via `dispatcher["dishka_container"]` (not auto-injected in startup)
- Shutdown handlers MUST handle own errors — aiogram does not catch exceptions per-handler
- Topic: `setup_bot_info` + `provide_menu` at startup, delete menu at shutdown
- Dev: `register_redis_hook_globally()` on dp (Redis flush at startup/shutdown). Seed hooks via `register_seeds_hook_handler()` in trainee feature `setup()`
## Webhook API (separate process)
- Webhook API is a separate FastAPI process: `api_main.py` (root level, shared for all bots)
- Run via `uvicorn api_main:create_app --factory`
- Shared routes (health) in `libs/api/routes/`; domain routes (unitalk) stay in `call_bot/api/routes/`
- Bot process does polling only — no webhook server
- Both share Redis + Supabase via separate connections
## Non-Dishka components
- `create_dp()` is plain factory, NOT in Dishka (circular bootstrap)
