# Phase 79: Telegram Webhook Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace Telegram long-polling with webhook delivery, merge two processes (bot + api) into one FastAPI process.

**Architecture:** Single FastAPI app factory in `main.py` with aiogram Dispatcher created in lifespan. Telegram sends updates via HTTPS POST → Caddy → FastAPI → `dp.feed_webhook_update()`. `api_main.py` deleted. One Dishka container with all providers. Design: `docs/plans/2026-04-08-phase79-webhook-design.md`.

**Tech Stack:** FastAPI, aiogram 3.x (webhook mode), uvicorn + uvloop, Dishka DI, Docker Compose

---

## File Structure

### New files
| File | Purpose |
|------|---------|
| `libs/api/routes/telegram.py` | `POST /webhook/telegram` — validate secret, parse Update, feed to Dispatcher |
| `tests/libs/api/test_telegram_webhook.py` | Webhook endpoint tests: auth, routing, error cases |
| `.claude/rules/dev-setup.md` | How to run locally with ngrok for dev |

### Modified files
| File | What changes |
|------|-------------|
| `libs/config.py` | Add `domain: str`, `telegram_webhook_secret: str` to Settings + prod validator |
| `tests/libs/test_config.py` | Tests for new settings fields + prod validation |
| `main.py` | Complete rewrite: FastAPI app factory + lifespan (merges `main.py` + `api_main.py`) |
| `.env` | Add `TELEGRAM_WEBHOOK_SECRET`, add `DATABASE_URL` comment |
| `.env.test` | Add `TELEGRAM_WEBHOOK_SECRET=test-secret`, `DOMAIN=localhost` |
| `.env.example` | Add `TELEGRAM_WEBHOOK_SECRET`, `DOMAIN` section |
| `deployment/call-bot/Dockerfile` | CMD → uvicorn, remove STOPSIGNAL |
| `deployment/call-bot/compose.yaml` | Remove `bot` service, update `api` + watchdog |
| `.github/workflows/deploy.yml` | Add new env vars, remove OAuth, remove `bot` |
| `.claude/rules/main.md` | Rewrite for webhook mode |
| `.claude/rules/project-structure.md` | Update `main.py` description, remove `api_main.py`, add `telegram.py` |
| `docs/call/system/error-reporting.md` | Remove reference to two processes |

### Deleted files
| File | Reason |
|------|--------|
| `api_main.py` | Merged into `main.py` |

---

### Task 1: Settings — add domain + telegram_webhook_secret

**Files:**
- Modify: `libs/config.py:46-108`
- Modify: `tests/libs/test_config.py`
- Modify: `.env.test`

- [ ] **Step 1: Write failing tests for new settings fields**

Add to `tests/libs/test_config.py`:

```python
# In class TestSettings:

    def test_domain_default_empty(self, monkeypatch: pytest.MonkeyPatch) -> None:
        _env_vars(monkeypatch)
        monkeypatch.delenv("DOMAIN", raising=False)
        s = Settings(_env_file=None)  # type: ignore[call-arg]
        assert s.domain == ""

    def test_domain_from_env(self, monkeypatch: pytest.MonkeyPatch) -> None:
        _env_vars(monkeypatch, DOMAIN="bots.example.org")
        s = Settings(_env_file=None)  # type: ignore[call-arg]
        assert s.domain == "bots.example.org"

    def test_telegram_webhook_secret_default_empty(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        _env_vars(monkeypatch)
        monkeypatch.delenv("TELEGRAM_WEBHOOK_SECRET", raising=False)
        s = Settings(_env_file=None)  # type: ignore[call-arg]
        assert s.telegram_webhook_secret == ""

    def test_telegram_webhook_secret_from_env(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        _env_vars(monkeypatch, TELEGRAM_WEBHOOK_SECRET="my-secret-123")
        s = Settings(_env_file=None)  # type: ignore[call-arg]
        assert s.telegram_webhook_secret == "my-secret-123"
```

Add to `class TestProdConfigValidation`:

```python
    def test_prod_rejects_empty_domain(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        _env_vars(
            monkeypatch,
            DEBUG="false",
            REDIS_URL="redis://localhost",
            CALL__UNITALK_API_TOKEN="tok",
            CALL__UNITALK_WEBHOOK_SECRET="sec",
        )
        monkeypatch.delenv("DOMAIN", raising=False)
        with pytest.raises(ValidationError, match="domain"):
            Settings(_env_file=None)  # type: ignore[call-arg]

    def test_prod_rejects_empty_telegram_webhook_secret(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        _env_vars(
            monkeypatch,
            DEBUG="false",
            REDIS_URL="redis://localhost",
            CALL__UNITALK_API_TOKEN="tok",
            CALL__UNITALK_WEBHOOK_SECRET="sec",
            DOMAIN="bots.example.org",
        )
        monkeypatch.delenv("TELEGRAM_WEBHOOK_SECRET", raising=False)
        with pytest.raises(ValidationError, match="telegram_webhook_secret"):
            Settings(_env_file=None)  # type: ignore[call-arg]
```

Also update `test_prod_passes_with_all_fields` to include new required fields:

```python
    def test_prod_passes_with_all_fields(self, monkeypatch: pytest.MonkeyPatch) -> None:
        _env_vars(
            monkeypatch,
            DEBUG="false",
            REDIS_URL="redis://localhost",
            CALL__UNITALK_API_TOKEN="tok",
            CALL__UNITALK_WEBHOOK_SECRET="sec",
            DOMAIN="bots.example.org",
            TELEGRAM_WEBHOOK_SECRET="tg-secret",
        )
        s = Settings(_env_file=None)  # type: ignore[call-arg]
        assert s.redis_url == "redis://localhost"
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest tests/libs/test_config.py -v -x`
Expected: FAIL — `domain` and `telegram_webhook_secret` attributes don't exist on Settings.

- [ ] **Step 3: Add fields to Settings and update prod validator**

In `libs/config.py`, add two fields to `Settings` class (after `database_url`):

```python
    # Telegram webhook
    domain: str = ""
    telegram_webhook_secret: str = ""
```

Update `_check_prod_required` validator — add to the `required` dict:

```python
        required = {
            "redis_url": self.redis_url,
            "domain": self.domain,
            "telegram_webhook_secret": self.telegram_webhook_secret,
            "call.unitalk_api_token": self.call.unitalk_api_token,
            "call.unitalk_webhook_secret": self.call.unitalk_webhook_secret,
        }
```

- [ ] **Step 4: Update .env.test with new fields**

Add to `.env.test` (after `REDIS_URL` line):

```
# Telegram webhook
TELEGRAM_WEBHOOK_SECRET=test-secret
DOMAIN=localhost
```

- [ ] **Step 5: Fix existing prod validation tests**

The existing `test_prod_rejects_empty_redis_url`, `test_prod_rejects_empty_unitalk_token`, and `test_prod_rejects_empty_webhook_secret` tests may fail now because the new required fields (`domain`, `telegram_webhook_secret`) also fail validation. Update them to provide the new required fields:

`test_prod_rejects_empty_redis_url` — add `DOMAIN="x"`, `TELEGRAM_WEBHOOK_SECRET="s"` (but NOT `REDIS_URL`).
`test_prod_rejects_empty_unitalk_token` — add `DOMAIN="x"`, `TELEGRAM_WEBHOOK_SECRET="s"`.
`test_prod_rejects_empty_webhook_secret` — add `DOMAIN="x"`, `TELEGRAM_WEBHOOK_SECRET="s"`.

- [ ] **Step 6: Run tests to verify they pass**

Run: `pytest tests/libs/test_config.py -v`
Expected: ALL PASS.

- [ ] **Step 7: Commit**

```bash
git add libs/config.py tests/libs/test_config.py .env.test
git commit -m "feat: add domain + telegram_webhook_secret to Settings"
```

---

### Task 2: Telegram webhook endpoint + tests

**Files:**
- Create: `libs/api/routes/telegram.py`
- Create: `tests/libs/api/test_telegram_webhook.py`

- [ ] **Step 1: Write failing tests for the webhook endpoint**

Create `tests/libs/api/test_telegram_webhook.py`:

```python
"""Tests for Telegram webhook endpoint."""

from unittest.mock import AsyncMock, MagicMock, patch

from fastapi import FastAPI
from fastapi.testclient import TestClient

from libs.api.routes.telegram import router

SECRET = "test-webhook-secret"


def _make_app(
    *,
    settings: MagicMock | None = None,
    dp: AsyncMock | None = None,
    bot: MagicMock | None = None,
) -> FastAPI:
    app = FastAPI()
    app.include_router(router)
    app.state.settings = settings or MagicMock(telegram_webhook_secret=SECRET)
    app.state.dp = dp or AsyncMock()
    app.state.bot = bot or MagicMock()
    return app


VALID_UPDATE = {
    "update_id": 123456,
    "message": {
        "message_id": 1,
        "date": 1234567890,
        "chat": {"id": 100, "type": "private"},
        "text": "/start",
    },
}


class TestSecretValidation:
    def test_rejects_missing_secret(self) -> None:
        app = _make_app()
        with TestClient(app, raise_server_exceptions=False) as client:
            resp = client.post("/webhook/telegram", json=VALID_UPDATE)
            assert resp.status_code == 403

    def test_rejects_wrong_secret(self) -> None:
        app = _make_app()
        with TestClient(app, raise_server_exceptions=False) as client:
            resp = client.post(
                "/webhook/telegram",
                json=VALID_UPDATE,
                headers={"X-Telegram-Bot-Api-Secret-Token": "wrong"},
            )
            assert resp.status_code == 403

    def test_accepts_correct_secret(self) -> None:
        app = _make_app()
        with TestClient(app, raise_server_exceptions=False) as client:
            resp = client.post(
                "/webhook/telegram",
                json=VALID_UPDATE,
                headers={"X-Telegram-Bot-Api-Secret-Token": SECRET},
            )
            assert resp.status_code == 200


class TestUpdateDispatch:
    def test_feeds_update_to_dispatcher(self) -> None:
        dp = AsyncMock()
        bot = MagicMock()
        app = _make_app(dp=dp, bot=bot)
        with TestClient(app, raise_server_exceptions=False) as client:
            client.post(
                "/webhook/telegram",
                json=VALID_UPDATE,
                headers={"X-Telegram-Bot-Api-Secret-Token": SECRET},
            )
        dp.feed_webhook_update.assert_awaited_once()
        args = dp.feed_webhook_update.call_args
        assert args[0][0] is bot  # first positional arg is bot

    def test_returns_200_even_if_dispatch_fails(self) -> None:
        dp = AsyncMock()
        dp.feed_webhook_update.side_effect = RuntimeError("handler error")
        app = _make_app(dp=dp)
        with TestClient(app, raise_server_exceptions=False) as client:
            resp = client.post(
                "/webhook/telegram",
                json=VALID_UPDATE,
                headers={"X-Telegram-Bot-Api-Secret-Token": SECRET},
            )
            assert resp.status_code == 200

    def test_malformed_json_returns_200(self) -> None:
        """Malformed body must not cause 4xx/5xx that triggers Telegram retries."""
        app = _make_app()
        with TestClient(app, raise_server_exceptions=False) as client:
            resp = client.post(
                "/webhook/telegram",
                content=b"not json",
                headers={
                    "X-Telegram-Bot-Api-Secret-Token": SECRET,
                    "Content-Type": "application/json",
                },
            )
            assert resp.status_code == 200

    def test_empty_json_object_returns_200(self) -> None:
        """Empty update object — should not crash."""
        app = _make_app()
        with TestClient(app, raise_server_exceptions=False) as client:
            resp = client.post(
                "/webhook/telegram",
                json={},
                headers={"X-Telegram-Bot-Api-Secret-Token": SECRET},
            )
            assert resp.status_code == 200

    def test_returns_503_before_dp_initialized(self) -> None:
        """Request arriving before lifespan sets dp/bot returns 503."""
        app = FastAPI()
        app.include_router(router)
        app.state.settings = MagicMock(telegram_webhook_secret=SECRET)
        # dp and bot NOT set — simulates request during startup
        with TestClient(app, raise_server_exceptions=False) as client:
            resp = client.post(
                "/webhook/telegram",
                json=VALID_UPDATE,
                headers={"X-Telegram-Bot-Api-Secret-Token": SECRET},
            )
            assert resp.status_code == 503
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest tests/libs/api/test_telegram_webhook.py -v -x`
Expected: FAIL — `libs.api.routes.telegram` module does not exist.

- [ ] **Step 3: Implement the webhook endpoint**

Create `libs/api/routes/telegram.py`:

```python
"""Telegram webhook endpoint."""

import hmac

import structlog
from aiogram.types import Update
from fastapi import APIRouter, Request, Response

logger = structlog.get_logger(__name__)

router = APIRouter()


@router.post("/webhook/telegram")
async def telegram_webhook(request: Request) -> Response:
    """Receive Telegram update via webhook, validate secret, feed to Dispatcher.

    Always returns 200 — Telegram retries on 4xx/5xx, so any non-200 response
    from a permanent error (bad JSON, invalid update) causes infinite retries.
    """
    secret = request.headers.get("X-Telegram-Bot-Api-Secret-Token", "")
    if not hmac.compare_digest(secret, request.app.state.settings.telegram_webhook_secret):
        logger.warning("telegram_webhook_invalid_secret")
        return Response(status_code=403)

    # Guard: dp/bot may not be set yet if request arrives during lifespan startup
    dp = getattr(request.app.state, "dp", None)
    bot = getattr(request.app.state, "bot", None)
    if dp is None or bot is None:
        return Response(status_code=503)

    # Parse body — separate try to distinguish JSON errors from dispatch errors
    try:
        body = await request.json()
    except Exception:
        logger.warning("telegram_webhook_invalid_json")
        return Response(status_code=200)  # permanent error — don't retry

    # Parse Update and dispatch — separate try for observability
    try:
        update = Update.model_validate(body, context={"bot": bot})
    except Exception:
        logger.exception("telegram_webhook_parse_failed")
        return Response(status_code=200)  # permanent error — don't retry

    try:
        await dp.feed_webhook_update(bot, update)
    except Exception:
        # Broad catch intentional at HTTP boundary — TelegramErrorMiddleware
        # handles errors inside Dispatcher, this catches anything that escapes it
        logger.exception("telegram_webhook_dispatch_failed")
    return Response(status_code=200)
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `pytest tests/libs/api/test_telegram_webhook.py -v`
Expected: ALL PASS.

- [ ] **Step 5: Commit**

```bash
git add libs/api/routes/telegram.py tests/libs/api/test_telegram_webhook.py
git commit -m "feat: add Telegram webhook endpoint"
```

---

### Task 3: Rewrite main.py — FastAPI app factory + lifespan

**Files:**
- Modify: `main.py` (complete rewrite)

The new `main.py` merges logic from the old `main.py` (Dispatcher setup, dev hooks, bot info) and `api_main.py` (FastAPI factory, lifespan, routes, Dishka). The `create_dp()` function signature stays the same — existing tests pass.

- [ ] **Step 1: Rewrite main.py**

Replace entire content of `main.py` with:

```python
"""Bot entry point — FastAPI + aiogram webhook."""

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from itertools import chain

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
    """Build Dispatcher with middleware and routers."""
    dp = Dispatcher(storage=storage, fsm_strategy=FSMStrategy.USER_IN_TOPIC)
    for mw in get_global_middleware():
        dp.update.outer_middleware(mw)
    dp.callback_query.middleware(ThrottleMiddleware())
    for feature_router in chain(discover_call_features(), discover_visa_features()):
        dp.include_router(feature_router)
    return dp


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Startup: migrations, bot info, Dispatcher, webhook. Shutdown: cleanup."""
    loop = asyncio.get_running_loop()
    loop.set_task_factory(asyncio.eager_task_factory)
    logger.info("app_starting")

    settings = app.state.settings
    container = app.state.dishka_container

    try:
        pool = await container.get(asyncpg.Pool)
        await run_migrations(pool)

        bot = await container.get(Bot)
        setup_telegram_error_handler(
            bot, settings.error_topic_group_id, settings.error_topic_id
        )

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

        if settings.debug and settings.call.ngrok_auth_token:
            from call_bot.ngrok_tunnel import start_tunnel

            await asyncio.to_thread(
                start_tunnel,
                port=settings.call.webhook_port,
                auth_token=settings.call.ngrok_auth_token,
                domain=settings.call.ngrok_domain,
            )

        # In dev: use ngrok domain for webhook URL (Telegram rejects localhost)
        # In prod: use settings.domain (e.g. bots-prod.duckdns.org)
        domain = settings.call.ngrok_domain if settings.debug and settings.call.ngrok_domain else settings.domain
        webhook_url = f"https://{domain}/webhook/telegram"
        # drop_pending_updates=True on initial switch from polling
        # — safe to remove after first successful deploy
        async with asyncio.timeout(30):
            await bot.set_webhook(
                webhook_url,
                secret_token=settings.telegram_webhook_secret,
                drop_pending_updates=True,
            )
        logger.info("telegram_webhook_set", url=webhook_url)

        await dp.emit_startup()
    except Exception:
        # Log here — no outer handler. raise re-propagates to uvicorn to abort startup
        logger.exception("startup_failed")
        await container.close()
        raise

    yield

    # Shutdown — each step in own try/except to ensure all run
    try:
        await dp.emit_shutdown()
    except Exception:
        logger.exception("shutdown_error", step="emit_shutdown")
    try:
        async with asyncio.timeout(10):
            await bot.delete_webhook()
    except Exception:
        logger.exception("shutdown_error", step="delete_webhook")
    try:
        await bot.session.close()
    except Exception:
        logger.exception("shutdown_error", step="bot_session_close")
    if settings.debug and settings.call.ngrok_auth_token:
        try:
            from call_bot.ngrok_tunnel import stop_tunnel

            await asyncio.to_thread(stop_tunnel)
        except Exception:
            logger.exception("shutdown_error", step="stop_tunnel")
    try:
        await container.close()
    except Exception:
        logger.exception("shutdown_error", step="container_close")
    logger.info("app_stopped")


def create_app() -> FastAPI:
    """App factory for ``uvicorn main:create_app --factory``."""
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

    # Full Dishka container — all providers. Dispatcher uses all providers during
    # feed_webhook_update(), so minimal-set principle doesn't apply here
    container = make_async_container(
        *get_libs_providers(),
        *get_call_providers(),
        *get_visa_providers(),
        FastapiProvider(),
    )
    setup_dishka(container, app)

    return app
```

- [ ] **Step 2: Add max_connections to Redis client in InfraProvider**

In `libs/providers/infra.py`, add `max_connections=20` to the `Redis.from_url()` call:

```python
        client: Redis = Redis.from_url(
            settings.redis_url,
            decode_responses=True,
            max_connections=20,
            socket_timeout=5,
            socket_connect_timeout=10,
            socket_keepalive=True,
            health_check_interval=30,
        )
```

Without `max_connections`, redis-py allows unlimited TCP connections (default 2³¹). After merging two processes into one, all Redis traffic goes through a single client — explicitly capping at 20 makes the connection budget auditable. The RedisStorage in `StorageProvider` already has its own connection pool via `Retry` config; that pool also needs `max_connections` but is configured separately in `call_bot/providers/storage.py` — add `"max_connections": 20` to `connection_kwargs` there.

- [ ] **Step 3: Run existing main.py tests**

Run: `pytest tests/call_bot/test_main.py -v`
Expected: ALL PASS — `create_dp()` signature unchanged, `TestCreateDispatcher` and `TestSetupBotInfo` pass.

- [ ] **Step 4: Run full test suite to check no regressions**

Run: `pytest tests/call_bot/ tests/libs/ -v`
Expected: ALL PASS.

- [ ] **Step 5: Commit**

```bash
git add main.py libs/providers/infra.py call_bot/providers/storage.py
git commit -m "feat: rewrite main.py as FastAPI app factory with webhook"
```

---

### Task 4: Delete api_main.py

**Files:**
- Delete: `api_main.py`

- [ ] **Step 1: Verify no imports reference api_main**

Run: `grep -r "api_main" --include="*.py" . | grep -v __pycache__ | grep -v docs/`
Expected: NO matches in source code or tests (already verified — tests import routers directly).

- [ ] **Step 2: Delete api_main.py**

```bash
git rm api_main.py
```

- [ ] **Step 3: Run tests to confirm nothing breaks**

Run: `pytest tests/call_bot/ tests/libs/ -v`
Expected: ALL PASS.

- [ ] **Step 4: Commit**

```bash
git commit -m "chore: delete api_main.py (merged into main.py)"
```

---

### Task 5: Update env files

**Files:**
- Modify: `.env`
- Modify: `.env.example`

Note: `.env.test` already updated in Task 1.

- [ ] **Step 1: Update .env**

Add after the `DOMAIN=bots-prod.duckdns.org` line:

```
TELEGRAM_WEBHOOK_SECRET=
```

(Empty — will be set on server via deploy.yml. This is the local mirror of prod config.)

- [ ] **Step 2: Update .env.example**

Add a `# Telegram webhook` section after the Caddy section:

```
# Telegram webhook (required in production)
# DOMAIN=your-bot.duckdns.org  (already in Caddy section — shared)
# TELEGRAM_WEBHOOK_SECRET=your-random-secret-string
```

Also add `DOMAIN` to the uncommented env vars (currently only in Caddy section as comment). Update the Caddy section comment to note DOMAIN is also used for webhook URL:

```
# Caddy reverse proxy + Telegram webhook URL (Docker only)
# DOMAIN=your-bot.duckdns.org
# DUCKDNS_API_TOKEN=your-duckdns-token
```

- [ ] **Step 3: Commit**

```bash
git add .env .env.example
git commit -m "chore: add TELEGRAM_WEBHOOK_SECRET to env files"
```

---

### Task 6: Dockerfile + compose.yaml + deploy.yml

**Files:**
- Modify: `deployment/call-bot/Dockerfile:59-66`
- Modify: `deployment/call-bot/compose.yaml:113-160,166,280`
- Modify: `.github/workflows/deploy.yml:107-165`

- [ ] **Step 1: Update Dockerfile**

Replace the last 4 lines of `deployment/call-bot/Dockerfile` (lines 62–66):

Before:
```dockerfile
# aiogram handles SIGINT, not SIGTERM
STOPSIGNAL SIGINT

CMD ["python", "main.py"]
```

After:
```dockerfile
CMD ["uvicorn", "main:create_app", "--factory", "--host", "0.0.0.0", "--port", "8080", "--loop", "uvloop", "--timeout-graceful-shutdown", "25"]
```

Note: `--timeout-graceful-shutdown 25` must be less than `stop_grace_period: 30s` in compose.yaml — gives uvicorn 25s to drain in-flight requests before Docker sends SIGKILL at 30s.

- [ ] **Step 2: Update compose.yaml — remove bot service**

Delete the entire `bot` service block (lines 113–160 in current file: from `# Bot — Telegram polling` comment through the closing of the `bot` service).

- [ ] **Step 3: Update compose.yaml — update api service**

In the `api` service:

1. Remove the `command:` line (`command: ["uvicorn", "api_main:create_app", ...]`) — Dockerfile CMD will be used instead
2. Add Google Sheets volume mount (was only on `bot`):
   ```yaml
       volumes:
         - ./oauth_credentials.json:/app/oauth_credentials.json:ro
         - ./authorized_user.json:/app/authorized_user.json:ro
   ```
   Note: Phase 80 replaces these OAuth files with `service_account.json`. If deploying Phase 79 + 80 together, use the Phase 80 mount instead: `./service_account.json:/app/service_account.json:ro`

- [ ] **Step 4: Update compose.yaml — update watchdog + healthcheck**

Change watchdog `WATCH_CONTAINERS` from `"bot,api,postgres,caddy,redis"` to `"api,postgres,caddy,redis"`.

Also change `api` healthcheck `timeout: 10s` → `timeout: 5s` for consistency with all other services (postgres, redis, caddy, watchdog all use 5s).

- [ ] **Step 5: Update deploy.yml — env generation**

In the `.env` heredoc, add:

```
TELEGRAM_WEBHOOK_SECRET=${{ secrets.TELEGRAM_WEBHOOK_SECRET }}
```

(DOMAIN is already present in the env generation.)

- [ ] **Step 6: Update deploy.yml — remove bot from docker commands**

Change `docker compose pull bot api` → `docker compose pull api`.

Also change `docker compose up -d` → `docker compose up -d --remove-orphans`. Without `--remove-orphans`, the old `bot` container stays running as an orphan after removing it from compose.yaml — it would continue polling alongside the new webhook, causing duplicate update processing.

- [ ] **Step 7: Verify Dockerfile syntax**

Run: `docker build --check -f deployment/call-bot/Dockerfile .` (if available) or visually verify the Dockerfile is syntactically correct.

- [ ] **Step 8: Verify compose.yaml syntax**

Run: `cd deployment/call-bot && docker compose config --quiet && cd -`
Expected: exit 0, no errors.

- [ ] **Step 9: Commit**

```bash
git add deployment/call-bot/Dockerfile deployment/call-bot/compose.yaml .github/workflows/deploy.yml
git commit -m "feat: Docker webhook config — remove bot container, uvicorn CMD"
```

---

### Task 7: Update rules + specs

**Files:**
- Modify: `.claude/rules/main.md`
- Modify: `.claude/rules/project-structure.md`
- Modify: `docs/call/system/error-reporting.md`
- Create: `.claude/rules/dev-setup.md`

- [ ] **Step 1: Rewrite .claude/rules/main.md**

Replace entire content with:

```markdown
# main.py Patterns
## Boot order (CRITICAL)
1. `create_app()` — app factory called by uvicorn
2. `get_settings()` FIRST — reads `.env` via Pydantic-settings
3. `setup_logging(json_logs=not settings.debug)` — uses parsed settings for dev/prod mode
4. Create FastAPI app with lifespan, include routers, mount static files
5. `make_async_container()` → `setup_dishka()` — full provider set (libs + call_bot + visa_bot + FastapiProvider)
## Lifespan startup (CRITICAL)
1. `eager_task_factory` — set on event loop for sync-path task optimization
2. `run_migrations(pool)` — applies unapplied SQL from `db/migrations/call_bot/`
3. `setup_telegram_error_handler(bot, ...)` — ERROR+ logs → Telegram topic
4. `setup_bot_info(bot, ...)` — bot name, description, commands
5. `create_dp(storage)` → `dp["dishka_container"] = container` → `setup_dishka_aiogram()`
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
## Webhook API routes
- `libs/api/routes/telegram.py` — Telegram webhook
- `call_bot/api/routes/` — Unitalk webhook (CALL_END, CALL_ANSWER)
- `call_bot/api/routes/webapp/` — Mini App form + error reporting
- `libs/api/routes/health.py` — liveness probe
- `webapp/` — static files (Mini App HTML/CSS/JS)
## Environment files
- **`.env`** — mirrors production server config. Same values as on AWS
- **`.env.test`** — development/test config (local Postgres, local Redis). Loaded when `ENV=test`
- **`.env.example`** — template with placeholder values, committed to git
## Non-Dishka components
- `create_dp()` is plain factory, NOT in Dishka (circular bootstrap)
```

- [ ] **Step 2: Update .claude/rules/project-structure.md**

Find the `main.py` line and update its comment:

```
main.py                          # Entry point: create_app() FastAPI factory — uvicorn main:create_app --factory
```

Remove the `api_main.py` line entirely.

Add `telegram.py` to `libs/api/routes/`:

```
      telegram.py                # POST /webhook/telegram — validate secret, feed Update to Dispatcher
```

- [ ] **Step 3: Update .claude/rules/database.md — advisory lock comment**

In rule #18, change "advisory lock prevents races (bot + API start concurrently)" to "advisory lock kept for safety — single process after Phase 79 webhook merge, but lock prevents races if a second process is ever added".

- [ ] **Step 4: Update docs/call/system/error-reporting.md**

Replace line 6 (`- Setup in both \`main.py\` (bot process) and \`api_main.py\` (webhook/API process)`) with:

```
- Setup in `main.py` lifespan (single process handles both Telegram webhook and API)
```

- [ ] **Step 5: Create .claude/rules/dev-setup.md**

```markdown
# Dev Setup (Local Development)
## Prerequisites
- Python 3.13+, uv, Docker (for Postgres + Redis)
- ngrok account with static domain (for Telegram + Unitalk webhooks)
## Running locally
1. Start infrastructure: `docker compose -f deployment/call-bot/compose.yaml up -d postgres redis`
2. Set `ENV=test` in PyCharm run config or shell
3. Run: `ENV=test uvicorn main:create_app --factory --port 8080 --reload`
4. In another terminal: `ngrok http 8080 --domain=your-static-domain.ngrok-free.dev`
5. Bot receives Telegram updates via webhook through ngrok
## Environment
- `.env.test` has `DEBUG=True`, local Postgres (`bots_dev`), local Redis (`localhost:6379/1`)
- ngrok config: `CALL__NGROK_AUTH_TOKEN` and `CALL__NGROK_DOMAIN` in `.env.test`
- Lifespan auto-starts ngrok tunnel when `settings.debug` and `ngrok_auth_token` set
## Testing
- `pytest tests/call_bot/ tests/libs/` — call_bot test suite (~15s)
- `pytest tests/` — full suite (~50s, before merge to main only)
## Webhook endpoints (all through ngrok)
- Telegram: `https://{ngrok-domain}/webhook/telegram`
- Unitalk: `https://{ngrok-domain}/webhook/unitalk`
- Mini App: `https://{ngrok-domain}/webapp`
```

- [ ] **Step 6: Commit**

```bash
git add .claude/rules/main.md .claude/rules/project-structure.md .claude/rules/dev-setup.md .claude/rules/database.md docs/call/system/error-reporting.md
git commit -m "docs: update rules and specs for webhook migration"
```

---

### Task 8: Final verification

- [ ] **Step 1: Run full test suite**

Run: `pytest tests/call_bot/ tests/libs/ -v`
Expected: ALL PASS.

- [ ] **Step 2: Run lint**

Run: `ruff check . && ruff format --check .`
Expected: No errors.

- [ ] **Step 3: Run mypy**

Run: `mypy main.py libs/api/routes/telegram.py libs/config.py`
Expected: No errors.

- [ ] **Step 4: Verify api_main.py is gone**

Run: `test ! -f api_main.py && echo "OK: api_main.py deleted"`
Expected: "OK: api_main.py deleted"

- [ ] **Step 5: Verify compose.yaml has no bot service**

Run: `grep -c "bot:" deployment/call-bot/compose.yaml`
Expected: 0 (no `bot:` service key — but may match `duckdns-token` or other substrings, so use: `grep "^  bot:" deployment/call-bot/compose.yaml` should return nothing).
