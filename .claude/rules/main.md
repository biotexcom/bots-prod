# main.py Patterns
## Boot order (CRITICAL)
1. `create_app()` — app factory called by uvicorn.
2. `get_settings()` FIRST — reads `.env` via Pydantic-settings.
3. `setup_logging(json_logs=not settings.debug)` — uses parsed settings for dev/prod mode.
4. Create FastAPI app with lifespan, include routers, mount static files.
5. `make_async_container()` → `setup_dishka()` — full provider set (libs + call_bot + potential + FastapiProvider).
6. `create_dp()` — registers `CallbackAnswerMiddleware(pre=True)` BEFORE `ThrottleMiddleware` on `dp.callback_query.middleware()`. **Enforced** — the CallbackAnswer-before-Throttle pair INSIDE `create_dp()` is guarded by `tests/apps/call_bot/features/trainee/test_callback_answer_middleware.py::TestCallbackAnswerMiddleware::test_callback_answer_middleware_before_throttle`, which builds the real `create_dp(storage)` and asserts the two middleware indexes. Step 6's own position in this list is not guarded — only the pair inside it is.
**Guidance (no mechanical guard) — steps 1–5 of this list, plus step 6's position in it.** They describe the sequence `create_app()` runs today; no test asserts that sequence, and none is worth writing: pinning implementation-order prose to a source grep is brittle — the anchors move with every refactor, and a drifted anchor either false-fires or passes vacuously. Exactly two orderings in this file are worth that cost, because their violation breaks production SILENTLY while every test stays green: step 6's middleware pair above, and «Lifespan startup» 5a below. Both are cited on their own line.
## Lifespan startup (CRITICAL)
1. `eager_task_factory` — set on event loop for sync-path task optimization.
2. `run_migrations(pool)` — applies unapplied SQL from `db/migrations/{call_bot,potential}/`.
3. `setup_telegram_error_handler(bot, ...)` — ERROR+ logs → Telegram topic.
4. `setup_bot_info(bot, ...)` — bot name, description, commands.
5. `create_dp(storage)` → `dp["dishka_container"] = container` → `setup_dishka_aiogram()`.
5a. `for r in await auto_discover_X(container): dp.include_router(r)` for every feature package (call_bot, potential). `auto_discover` stays ASYNC for forward-compat (APP-scope deps may be resolved inside `setup(container)`). MUST happen AFTER `setup_dishka_aiogram` so Dishka context is ready for `@inject` handlers. **Enforced** — guarded by `tests/test_rule_guards_drift.py::test_main_boot_order_critical_pairs`, which reads `main.py` and fails if any feature router is discovered/included before the `setup_dishka_aiogram(container=...)` call. That guard checks two pairs in total; its other pair is «Mount order» below, and it asserts nothing about any other step of this list.
6. Dev-only: `register_redis_hook_globally`, `run_seed`.
7. `bot.set_webhook(url, secret_token=...)` — registers webhook with Telegram.
8. `dp.emit_startup()` — fires startup hooks on all routers (bot_info, menus).
**Guidance (no mechanical guard) — every step of THIS list except 5a.** They describe the sequence the lifespan runs today; no test asserts it, for the same reason as the Boot-order note: pinning implementation-order prose to a source grep is brittle.
## Lifespan shutdown (CRITICAL)
Each step in own try/except — ensures all run even if one fails:
1. `dp.emit_shutdown()` — fires shutdown hooks.
2. `bot.delete_webhook()` — deregisters with `asyncio.timeout(10)`.
3. `bot.session.close()` — close aiohttp session (`InfraProvider.bot()` is non-yield).
4. `container.close()` — Dishka cleanup (Pool, Redis).
## Single process, single worker
- One uvicorn process with `--loop uvloop`.
- No `--workers N` — Dispatcher holds in-memory state (router tree, middleware, ThrottleMiddleware cache).
- `docker compose` runs one `api` container.
## Webhook flow
- Telegram → HTTPS → Caddy → `POST /webhook/telegram` → validate secret → `dp.feed_webhook_update()`.
- No polling fallback. Dev serves the webhook via a public HTTPS domain (sslip.io + Caddy), same as prod.
## Mount order (CRITICAL)
- `webapp_page_router` BEFORE `StaticFiles("/webapp")` — dynamic endpoint catches `GET /webapp`, StaticFiles serves `/webapp/css/`, `/webapp/src/`, etc.
## Webhook API routes
- `libs/api/routes/telegram.py` — Telegram webhook.
- `apps/call_bot/api/routes/` — Unitalk webhook (CALL_END, CALL_ANSWER).
- `apps/call_bot/api/routes/webapp/` — Mini App form + error reporting + dynamic page.
- `libs/api/routes/health.py` — liveness probe.
- `webapp/` — static files (Mini App HTML/CSS/JS).
## Non-Dishka components
- `create_dp()` is plain factory, NOT in Dishka (circular bootstrap).
- `create_dp()` does NOT include feature routers. Features resolved async in lifespan after Dishka wiring — see Lifespan startup step 5a.
