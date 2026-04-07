# main.py Patterns
## Boot order (CRITICAL)
1. `get_settings()` FIRST — `libs.config.get_settings()` reads `.env` file via Pydantic-settings
2. `setup_logging(json_logs=not settings.debug)` — uses parsed settings for correct dev/prod mode
3. `make_async_container()` → resolve `RedisStorage`, `Bot`, `asyncpg.Pool`
4. `run_migrations(pool)` — applies unapplied SQL migrations from `db/migrations/call_bot/`
5. `setup_telegram_error_handler(bot, ...)` — attaches ERROR+ logging handler to root logger
6. `create_dp()` → `dp["dishka_container"] = container` → `setup_dishka()`
7. `dp.start_polling(bot)` — triggers `emit_startup()` recursively through all routers
## Shutdown (CRITICAL)
- `finally` block: resilient loop — each step (`container.close()`, `bot.session.close()`) in own try/except to ensure all run
- Postgres container lifecycle managed by Docker Compose, not the bot process
## Feature lifecycle (router.startup / router.shutdown)
- Each feature registers own startup/shutdown in `setup()` via `@router.startup()` / `@router.shutdown()`
- aiogram calls `emit_startup()` recursively through router tree at `start_polling()`
- Dishka container available via `dispatcher["dishka_container"]` (not auto-injected in startup)
- Shutdown handlers MUST handle own errors — aiogram does not catch exceptions per-handler
- Topic: `setup_bot_info` + `provide_menu` at startup, delete menu at shutdown
## Webhook API (separate process)
- Webhook API is a separate FastAPI process: `api_main.py` (root level, shared for all bots)
- Run via `uvicorn api_main:create_app --factory`
- Shared routes (health) in `libs/api/routes/`; domain routes (unitalk) stay in `call_bot/api/routes/`
- Bot process does polling only — no webhook server
- Both share Redis + asyncpg Pool (Postgres) via separate connections. Supabase used by visa_bot only
## Environment files
- **`.env`** — mirrors production server config. Same values as on AWS. Used by `docker compose` and local `python main.py`
- **`.env.test`** — development/test config (local Postgres `bots_test`, local Redis `localhost:6379/1`). Loaded when `ENV=test`
- **`.env.example`** — template with placeholder values, committed to git
- Local development uses `.env.test` (via `ENV=test` in PyCharm/pytest). `.env` is NOT for local dev — it's the server config copy
## Non-Dishka components
- `create_dp()` is plain factory, NOT in Dishka (circular bootstrap)
