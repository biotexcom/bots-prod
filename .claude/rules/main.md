# main.py Patterns
## Boot order (CRITICAL)
1. `create_app()` — app factory called by uvicorn
2. `get_settings()` FIRST — reads `.env` via Pydantic-settings
3. `setup_logging(json_logs=not settings.debug)` — uses parsed settings for dev/prod mode
4. Create FastAPI app with lifespan, include routers, mount static files
5. `make_async_container()` → `setup_dishka()` — full provider set (libs + call_bot + visa_bot + FastapiProvider)
6. `create_dp()` — registers `CallbackAnswerMiddleware(pre=True)` BEFORE `ThrottleMiddleware` on `dp.callback_query.middleware()`
## Lifespan startup (CRITICAL)
1. `eager_task_factory` — set on event loop for sync-path task optimization
2. `run_migrations(pool)` — applies unapplied SQL from `db/migrations/call_bot/`
3. `setup_telegram_error_handler(bot, ...)` — ERROR+ logs → Telegram topic
4. `setup_bot_info(bot, ...)` — bot name, description, commands
5. `create_dp(storage)` → `dp["dishka_container"] = container` → `setup_dishka_aiogram()`
5a. `for r in await auto_discover_X(container): dp.include_router(r)` for every feature package (call_bot, visa_bot, potential). `auto_discover` is ASYNC because feature `setup(container)` may resolve APP-scope deps (e.g. `RedisPotentialSession` for `TopicFilter`). Features that don't need container ignore the argument. MUST happen AFTER `setup_dishka_aiogram` so middleware/filters inside `setup()` can use `container` + Dishka context is ready for `@inject` handlers.
6. Dev-only: `register_redis_hook_globally`, `run_seed`, `start_tunnel` (ngrok)
7. `bot.set_webhook(url, secret_token=...)` — registers webhook with Telegram
8. `dp.emit_startup()` — fires startup hooks on all routers (bot_info, menus)
## Lifespan shutdown (CRITICAL)
Each step in own try/except — ensures all run even if one fails:
1. `dp.emit_shutdown()` — fires shutdown hooks
2. `bot.delete_webhook()` — deregisters webhook with `asyncio.timeout(10)`
3. `bot.session.close()` — close aiohttp session (InfraProvider.bot() is non-yield)
4. `stop_tunnel()` — if dev ngrok was started, via `asyncio.to_thread`
5. `container.close()` — Dishka cleanup (Pool, Redis, Supabase)
## Single process, single worker
- One uvicorn process with `--loop uvloop`
- No `--workers N` — Dispatcher holds in-memory state (router tree, middleware, ThrottleMiddleware cache)
- `docker compose` runs one `api` container (no separate `bot` container)
## Webhook flow
- Telegram → HTTPS → Caddy → `POST /webhook/telegram` → validate secret → `dp.feed_webhook_update()`
- No polling fallback. Dev uses ngrok for webhook delivery
## Mount order (CRITICAL)
- `webapp_page_router` BEFORE `StaticFiles("/webapp")` — dynamic endpoint catches `GET /webapp`, StaticFiles serves `/webapp/css/`, `/webapp/src/`, etc.
## Webhook API routes
- `libs/api/routes/telegram.py` — Telegram webhook
- `call_bot/api/routes/` — Unitalk webhook (CALL_END, CALL_ANSWER)
- `call_bot/api/routes/webapp/` — Mini App form + error reporting + dynamic page
- `call_bot/api/routes/webapp/page.py` — `GET /webapp` dynamic page (embedded form data, no auth)
- `libs/api/routes/health.py` — liveness probe
- `webapp/` — static files (Mini App HTML/CSS/JS)
## Environment files
- **`.env`** — mirrors production server config. Same values as on AWS
- **`.env.test`** — development/test config (local Postgres, local Redis). Loaded when `ENV=test`
- **`.env.example`** — template with placeholder values, committed to git
## Non-Dishka components
- `create_dp()` is plain factory, NOT in Dishka (circular bootstrap)
- `create_dp()` does NOT include feature routers. Features resolved async in lifespan after Dishka wiring — see Lifespan startup step 5a.
