# Phase 79: Telegram Webhook — Design
## Problem
Bot uses `dp.start_polling()` — long-polling creates persistent outbound connections, adds latency (~1-3s per update), wastes resources on a small EC2 instance. Two separate processes (bot + api) duplicate infrastructure (Settings, logging, migrations, error handler, Dishka container).
## Solution
Replace polling with Telegram webhook. Merge bot + api into **one FastAPI process**. Telegram sends updates via HTTPS POST to our endpoint.
## Architecture
### Before (polling + separate API)
```
Telegram ←(long-poll)→ [bot container: main.py, polling]
Unitalk  →(webhook)→   [api container: api_main.py, FastAPI]
Browser  →(webapp)→     [api container]
```
Two processes, two Dishka containers, two sets of connections (Redis, Postgres).
### After (webhook only)
```
Telegram →(webhook)→ [Caddy] → [api container: main.py, FastAPI+aiogram]
Unitalk  →(webhook)→ [Caddy] → [api container]
Browser  →(webapp)→  [Caddy] → [api container]
```
One process, one Dishka container, one set of connections.
## Key Decisions
### 1. One process, one entry point
`main.py` = FastAPI app factory (`create_app()`) with full Dishka container (libs + call_bot + visa_bot providers). `api_main.py` deleted.
**Why:** polling was the only reason for two processes. Webhook removes that reason. One process = less RAM, no provider duplication, simpler deployment.
### 2. No polling fallback
Dev uses webhook via ngrok (same as Unitalk webhooks already do). No `dp.start_polling()` anywhere.
**Why:** maintaining two code paths (polling + webhook) creates testing burden and divergence risk. Ngrok already proven for Unitalk dev webhooks.
### 3. Container name stays `api`
The `bot` container is removed from compose.yaml. The remaining container keeps the name `api`.
**Why:** it's an HTTP server (FastAPI + uvicorn), not a polling bot. Caddy already references `api:8080`.
### 4. Uvicorn with uvloop, single worker
`CMD ["uvicorn", "main:create_app", "--factory", "--host", "0.0.0.0", "--port", "8080", "--loop", "uvloop"]`
Single worker only — aiogram Dispatcher holds in-memory state (router tree, middleware chain). Multiple workers = multiple Dispatchers with separate ThrottleMiddleware caches, separate connection pools, N startup hooks firing.
### 5. Webhook secret token
`TELEGRAM_WEBHOOK_SECRET` in Settings + GitHub Secrets. Passed to `bot.set_webhook(url, secret_token=...)`. Telegram sends it as `X-Telegram-Bot-Api-Secret-Token` header. Endpoint validates before processing.
### 6. Domain in Settings
`domain: str` added to Settings. Used for webhook URL construction: `f"https://{settings.domain}/webhook/telegram"`. Same env var as Caddy (`DOMAIN`), now shared.
## Files Changed
### New files
| File | Purpose |
|------|---------|
| `libs/api/routes/telegram.py` | `POST /webhook/telegram` — validate secret, parse Update, feed to Dispatcher |
### Modified files
| File | What changes |
|------|-------------|
| `main.py` | Complete rewrite: FastAPI app factory + lifespan (replaces polling). Merges logic from `main.py` + `api_main.py`. ~140 lines |
| `libs/config.py` | Add `domain: str`, `telegram_webhook_secret: str` to Settings |
| `deployment/call-bot/compose.yaml` | Remove `bot` container. Update `api` container: remove `command` override (use Dockerfile CMD). Add Google Sheets volume mount to `api` (was only on `bot`) |
| `deployment/call-bot/Dockerfile` | Change `CMD` to uvicorn command with `--loop uvloop`. Change `STOPSIGNAL SIGINT` → remove (uvicorn handles SIGTERM) |
| `.github/workflows/deploy.yml` | Remove `bot` from `docker compose pull`. Add `TELEGRAM_WEBHOOK_SECRET` and `DOMAIN` to .env generation. Update watchdog `WATCH_CONTAINERS` to remove `bot` |
| `.env` | Add `TELEGRAM_WEBHOOK_SECRET`, update `DOMAIN` comment |
| `.env.test` | Add `TELEGRAM_WEBHOOK_SECRET=test-secret`, `DOMAIN=localhost` |
| `.env.example` | Add `TELEGRAM_WEBHOOK_SECRET`, update `DOMAIN` comment |
### Deleted files
| File | Reason |
|------|--------|
| `api_main.py` | Merged into `main.py` |
### Test updates
| File | What changes |
|------|-------------|
| `tests/call_bot/api/` | Update imports: `api_main` → `main` |
| New: `tests/libs/api/test_telegram_webhook.py` | Test webhook endpoint: valid update, invalid secret → 403, malformed body → error |
## main.py Structure
```python
"""Bot entry point — FastAPI + aiogram webhook."""

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import asyncpg
import structlog
from aiogram import Bot, Dispatcher
from aiogram.fsm.storage.base import BaseStorage
from aiogram.fsm.storage.redis import RedisStorage
from aiogram.fsm.strategy import FSMStrategy
from dishka import make_async_container
from dishka.integrations.aiogram import setup_dishka as setup_dishka_aiogram
from dishka.integrations.fastapi import FastapiProvider, setup_dishka
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from call_bot.api.routes import router as unitalk_router
from call_bot.api.routes.webapp import router as webapp_router
from call_bot.features import auto_discover as discover_call_features
from call_bot.providers import get_all_providers as get_call_providers
from db.migrate import run_migrations
from libs.api.routes import health
from libs.api.routes.telegram import router as telegram_router
from libs.bot_info import setup_bot_info
from libs.common.telegram_error_handler import setup_telegram_error_handler
from libs.config import get_settings
from libs.logging_config import setup_logging
from libs.middleware import get_global_middleware
from libs.middleware.dispatcher.throttle import ThrottleMiddleware
from libs.providers import get_libs_providers
from libs.templates.bot_description import BotDescriptionTemplates as t
from visa_bot.features import auto_discover as discover_visa_features
from visa_bot.providers import get_all_providers as get_visa_providers

logger = structlog.get_logger(__name__)


def create_dp(storage: BaseStorage) -> Dispatcher:
    dp = Dispatcher(storage=storage, fsm_strategy=FSMStrategy.USER_IN_TOPIC)
    for mw in get_global_middleware():
        dp.update.outer_middleware(mw)
    dp.callback_query.middleware(ThrottleMiddleware())
    for router in discover_call_features():
        dp.include_router(router)
    for router in discover_visa_features():
        dp.include_router(router)
    return dp


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    loop = asyncio.get_running_loop()
    loop.set_task_factory(asyncio.eager_task_factory)
    logger.info("app_starting")

    settings = app.state.settings
    container = app.state.dishka_container

    try:
        pool = await container.get(asyncpg.Pool)
        await run_migrations(pool)

        bot = await container.get(Bot)
        setup_telegram_error_handler(bot, settings.error_topic_group_id, settings.error_topic_id)

        await setup_bot_info(
            bot,
            name=t.bot_name(),
            description_ru=t.description_ru(),
            description_uz=t.description_uz(),
            short_description_ru=t.short_description_ru(),
            short_description_uz=t.short_description_uz(),
        )

        storage = await container.get(RedisStorage)
        dp = create_dp(storage=storage)
        dp["dishka_container"] = container
        setup_dishka_aiogram(container=container, router=dp, auto_inject=True)
        app.state.dp = dp
        app.state.bot = bot

        if settings.debug:
            from libs.dev.redis_hooks import register_redis_hook_globally
            register_redis_hook_globally(dp, storage)

            from libs.dev.seed import run_seed
            try:
                await run_seed(pool)
            except Exception:
                logger.exception("dev_seed_failed")

            if settings.call.ngrok_auth_token:
                from call_bot.ngrok_tunnel import start_tunnel
                start_tunnel(
                    port=settings.call.webhook_port,
                    auth_token=settings.call.ngrok_auth_token,
                    domain=settings.call.ngrok_domain,
                )

        webhook_url = f"https://{settings.domain}/webhook/telegram"
        await bot.set_webhook(webhook_url, secret_token=settings.telegram_webhook_secret)
        logger.info("telegram_webhook_set", url=webhook_url)

        await dp.emit_startup()
    except Exception:
        logger.exception("startup_failed")
        await container.close()
        raise

    yield

    # Shutdown
    try:
        await dp.emit_shutdown()
    except Exception:
        logger.exception("shutdown_error", step="emit_shutdown")
    try:
        await bot.delete_webhook()
    except Exception:
        logger.exception("shutdown_error", step="delete_webhook")
    if settings.debug and settings.call.ngrok_auth_token:
        from call_bot.ngrok_tunnel import stop_tunnel
        stop_tunnel()
    await container.close()
    logger.info("app_stopped")


def create_app() -> FastAPI:
    settings = get_settings()
    setup_logging(json_logs=not settings.debug)

    app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None)
    app.state.settings = settings

    # Routes
    app.include_router(health.router)
    app.include_router(telegram_router)
    app.include_router(unitalk_router)
    app.include_router(webapp_router)
    app.mount("/webapp", StaticFiles(directory="webapp", html=True), name="webapp")

    @app.exception_handler(RequestValidationError)
    async def on_validation_error(
        request: Request,
        exc: RequestValidationError,
    ) -> JSONResponse:
        logger.error("webhook_validation_error", body=exc.body, errors=exc.errors())
        return JSONResponse(status_code=200, content={"ok": True})

    # Full Dishka container — all providers
    container = make_async_container(
        *get_libs_providers(),
        *get_call_providers(),
        *get_visa_providers(),
        FastapiProvider(),
    )
    setup_dishka(container, app)

    return app
```
## Webhook Endpoint
`libs/api/routes/telegram.py`:
```python
"""Telegram webhook endpoint."""

import structlog
from aiogram.types import Update
from fastapi import APIRouter, Request, Response

logger = structlog.get_logger(__name__)

router = APIRouter()


@router.post("/webhook/telegram")
async def telegram_webhook(request: Request) -> Response:
    secret = request.headers.get("X-Telegram-Bot-Api-Secret-Token", "")
    if secret != request.app.state.settings.telegram_webhook_secret:
        logger.warning("telegram_webhook_invalid_secret")
        return Response(status_code=403)

    body = await request.json()
    bot = request.app.state.bot
    update = Update.model_validate(body, context={"bot": bot})
    await request.app.state.dp.feed_webhook_update(bot, update)
    return Response(status_code=200)
```
## Deployment Changes
### compose.yaml
- Remove entire `bot` service block
- `api` service: remove `command` override (Dockerfile CMD used), add Google Sheets volume mount
- Watchdog: `WATCH_CONTAINERS: "api,postgres,caddy,redis"`
### Dockerfile
- `CMD ["uvicorn", "main:create_app", "--factory", "--host", "0.0.0.0", "--port", "8080", "--loop", "uvloop"]`
- Remove `STOPSIGNAL SIGINT` (uvicorn handles SIGTERM by default)
- Smoke test: `python -Ic "import call_bot"` stays (validates imports)
### deploy.yml
- `.env` generation: add `DOMAIN`, `TELEGRAM_WEBHOOK_SECRET`
- Remove `GOOGLE_OAUTH_CREDENTIALS_PATH`, `GOOGLE_AUTHORIZED_USER_PATH` (replaced by Phase 80 service account)
- Remove Google OAuth file writes (replaced by Phase 80)
- `docker compose pull api` (no `bot`)
### GitHub Secrets (via `gh` CLI)
- `gh secret set TELEGRAM_WEBHOOK_SECRET` — generate random string, set before first deploy
- `DOMAIN` already exists as env var, just add to .env template in deploy.yml
### First deploy only
- `drop_pending_updates=True` in `set_webhook()` for initial switch from polling. Remove after first successful deploy
## Caddy
No changes. `reverse_proxy api:8080` already routes all traffic to the api container. Telegram webhook, Unitalk webhook, webapp — all go through the same reverse proxy.
## Error Handling
No changes. `TelegramErrorMiddleware` catches unhandled exceptions in aiogram handlers → `logger.exception()` → `TelegramErrorHandler` sends to Telegram error topic. Webhook endpoint errors logged separately.
## Rules to Update
| File | What changes |
|------|-------------|
| `.claude/rules/main.md` | Rewrite: webhook mode, lifespan boot order, no polling, uvicorn CMD, single worker, `dp.emit_startup/shutdown` explicit |
| `.claude/rules/project-structure.md` | Update `main.py` description, remove `api_main.py`, add `libs/api/routes/telegram.py` |
| `.claude/rules/development-plan.md` | Update Phase 79 description to match final design |
## Rules to Create
| File | Purpose |
|------|---------|
| `.claude/rules/dev-setup.md` | How to run locally for development: ngrok setup, env vars, uvicorn command, testing Telegram + Unitalk webhooks. Step-by-step guide |
## Specs to Update
| File | What changes |
|------|-------------|
| `docs/call/system/error-reporting.md` | Update if it references polling or separate bot process |
## What Does NOT Change
- All aiogram features, handlers, middleware, FSM — identical behavior
- Redis FSM storage
- Dishka provider architecture (APP/REQUEST scopes)
- Unitalk webhook routes
- Webapp routes + static files
- Google Sheets integration
- Data in Postgres/Redis
- Caddy config
- Error handling flow
- Business logic specs in `docs/call/trainee/` — no business logic changes
