# Phase 51: API Refactor + Sentry Webhook → Telegram Error Topic

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Move FastAPI app from `call_bot/api/` to root level (shared API for all bots). Add Sentry webhook route that forwards alerts to Telegram error topic.

**Architecture:** Root-level `api_main.py` creates the shared FastAPI app, includes routes from `libs/api/routes/` (shared: health, sentry) and `call_bot/api/routes/` (domain: unitalk). Dishka container wires shared + call_bot providers. Sentry route receives alert webhook, verifies HMAC signature, formats message, sends to Telegram forum topic via Bot.

**Tech Stack:** FastAPI, Dishka, Pydantic, aiogram Bot, HMAC-SHA256, structlog

---

## File Map

| Action | File | Purpose |
|--------|------|---------|
| Create | `api_main.py` | Shared FastAPI entry point (moved from `call_bot/api/main.py`) |
| Create | `libs/api/__init__.py` | Package init |
| Create | `libs/api/routes/__init__.py` | Package init |
| Create | `libs/api/routes/health.py` | Health check (moved from `call_bot/api/routes/health.py`) |
| Create | `libs/api/routes/sentry.py` | Sentry alert webhook → Telegram error topic |
| Modify | `libs/config.py` | Add `error_topic_group_id`, `error_topic_id`, `sentry_webhook_secret` to Settings; remove `sentry_webhook_secret` + `error_topic_id` from CallBotConfig |
| Modify | `deployment/call-bot/compose.yaml` | Rename service `webhook` → `api`, update command |
| Modify | `deployment/call-bot/Caddyfile` | `reverse_proxy api:8080` |
| Modify | `.github/workflows/deploy.yml` | Update service name + env vars |
| Modify | `.env.example` | Update env var names |
| Delete | `call_bot/api/main.py` | Replaced by root `api_main.py` |
| Delete | `call_bot/api/routes/health.py` | Moved to `libs/api/routes/health.py` |
| Create | `tests/libs/api/__init__.py` | Test package |
| Create | `tests/libs/api/test_sentry.py` | Sentry webhook tests |
| Modify | `tests/call_bot/api/test_app.py` | Update imports (health route moved) |
| Modify | `tests/call_bot/api/test_unitalk.py` | Update imports (health route moved) |

---

## Task 1: Config Changes

**Files:**
- Modify: `libs/config.py`
- Modify: `.env.example`

### Changes to `libs/config.py`

**Settings** — add 3 fields for shared Sentry webhook:
```python
# After sentry_dsn field:
sentry_webhook_secret: str = ""

# Error topic for Sentry alerts → Telegram
error_topic_group_id: int = 0
error_topic_id: int = 0
```

**CallBotConfig** — remove `sentry_webhook_secret` and `error_topic_id` (both moved to shared Settings):
```python
# DELETE these lines:
error_topic_id: int | None = None
sentry_webhook_secret: str = ""
```

### Changes to `.env.example`

Add shared Sentry settings (remove call_bot-specific one):
```bash
# Remove: CALL__SENTRY_WEBHOOK_SECRET=...
# Add under Sentry section:
# SENTRY_WEBHOOK_SECRET=your-sentry-webhook-secret
# ERROR_TOPIC_GROUP_ID=-100123456789
# ERROR_TOPIC_ID=10
```

- [ ] **Step 1:** Edit `libs/config.py` — add 3 fields to `Settings`, remove `sentry_webhook_secret` from `CallBotConfig`
- [ ] **Step 2:** Edit `.env.example` — update env var names
- [ ] **Step 3:** Run `pytest tests/call_bot/api/ -v` — verify existing tests still pass (no config breakage)

---

## Task 2: Move Health Route to Shared Package

**Files:**
- Create: `libs/api/__init__.py` (empty)
- Create: `libs/api/routes/__init__.py` (empty)
- Create: `libs/api/routes/health.py` (copy from `call_bot/api/routes/health.py`)

The health route is identical — just moves to shared location.

`libs/api/routes/health.py`:
```python
"""Health check endpoint."""

from fastapi import APIRouter

router = APIRouter()


@router.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}
```

- [ ] **Step 1:** Create `libs/api/__init__.py` and `libs/api/routes/__init__.py` (empty files)
- [ ] **Step 2:** Create `libs/api/routes/health.py` — copy from `call_bot/api/routes/health.py`

---

## Task 3: Sentry Webhook Route (TDD)

**Files:**
- Create: `tests/libs/api/__init__.py`
- Create: `tests/libs/api/test_sentry.py`
- Create: `libs/api/routes/sentry.py`

### 3a. Sentry Webhook Model

Minimal Pydantic models for Sentry alert payload. Uses `extra="ignore"` — Sentry sends many fields we don't need.

`libs/api/routes/sentry.py` models:
```python
from pydantic import BaseModel, ConfigDict


class _SentryEvent(BaseModel):
    model_config = ConfigDict(extra="ignore")

    title: str = ""
    web_url: str = ""
    project_name: str = ""


class _SentryData(BaseModel):
    model_config = ConfigDict(extra="ignore")

    event: _SentryEvent = _SentryEvent()
    triggered_rule: str = ""


class SentryAlert(BaseModel):
    model_config = ConfigDict(extra="ignore")

    action: str = ""
    data: _SentryData = _SentryData()
```

### 3b. HMAC Verification

Sentry sends `Sentry-Hook-Signature` header = HMAC-SHA256(body, secret). Verification dependency:

```python
import hashlib
import hmac

from fastapi import HTTPException, Request

from libs.config import Settings


async def _verify_sentry_secret(request: Request) -> None:
    """Verify Sentry webhook signature (HMAC-SHA256)."""
    settings: Settings = await request.state.dishka_container.get(Settings)
    if not settings.sentry_webhook_secret:
        logger.warning("sentry_webhook_no_secret_configured")
        return
    signature = request.headers.get("Sentry-Hook-Signature", "")
    body = await request.body()
    expected = hmac.new(
        settings.sentry_webhook_secret.encode(),
        body,
        hashlib.sha256,
    ).hexdigest()
    if not hmac.compare_digest(signature, expected):
        raise HTTPException(status_code=403)
```

### 3c. Alert Formatting

```python
def _format_alert(alert: SentryAlert) -> str:
    """Format Sentry alert as Telegram HTML message."""
    event = alert.data.event
    parts = [f"<b>{event.title or 'Sentry Alert'}</b>"]
    if alert.data.triggered_rule:
        parts.append(f"Rule: {alert.data.triggered_rule}")
    if event.project_name:
        parts.append(f"Project: {event.project_name}")
    if event.web_url:
        parts.append(f'<a href="{event.web_url}">Open in Sentry</a>')
    return "\n".join(parts)
```

### 3d. Route Handler

```python
import structlog
from aiogram import Bot
from dishka.integrations.fastapi import DishkaRoute, FromDishka
from fastapi import APIRouter, Depends, Request, Response

logger = structlog.get_logger(__name__)

router = APIRouter(route_class=DishkaRoute)


@router.post("/webhook/sentry", dependencies=[Depends(_verify_sentry_secret)])
async def handle_sentry_alert(
    alert: SentryAlert,
    request: Request,
    bot: FromDishka[Bot],
    settings: FromDishka[Settings],
) -> Response:
    """Receive Sentry alert and forward to Telegram error topic."""
    resource = request.headers.get("Sentry-Hook-Resource", "")
    logger.info("sentry_webhook_received", action=alert.action, resource=resource)
    if alert.action != "triggered":
        return Response(status_code=200)

    if not settings.error_topic_group_id or not settings.error_topic_id:
        logger.warning("sentry_alert_no_topic_configured")
        return Response(status_code=200)

    text = _format_alert(alert)
    try:
        await bot.send_message(
            chat_id=settings.error_topic_group_id,
            message_thread_id=settings.error_topic_id,
            text=text,
        )
    except Exception:
        logger.exception("sentry_alert_send_failed")

    return Response(status_code=200)
```

### 3e. Tests (TDD)

Test file: `tests/libs/api/test_sentry.py`

Test app helper (similar to existing test_unitalk.py pattern):
```python
from unittest.mock import AsyncMock, MagicMock

from aiogram import Bot
from dishka import Provider, Scope, make_async_container, provide
from dishka.integrations.fastapi import setup_dishka
from fastapi import FastAPI
from fastapi.testclient import TestClient

from libs.api.routes import sentry
from libs.config import CallBotConfig, Settings

SECRET = "test-sentry-secret"
GROUP_ID = -100123456789
TOPIC_ID = 42


def _make_settings(
    *,
    secret: str = SECRET,
    group_id: int = GROUP_ID,
    topic_id: int = TOPIC_ID,
) -> Settings:
    return Settings(
        bot_token="t",
        supabase_url="http://x",
        supabase_key="k",
        debug=True,
        sentry_webhook_secret=secret,
        error_topic_group_id=group_id,
        error_topic_id=topic_id,
        call=CallBotConfig(),
    )


class _MockProvider(Provider):
    scope = Scope.REQUEST

    def __init__(self, bot: MagicMock, settings: Settings) -> None:
        super().__init__()
        self._bot = bot
        self._settings = settings

    @provide(scope=Scope.APP)
    def settings(self) -> Settings:
        return self._settings

    @provide(scope=Scope.APP)
    def bot(self) -> Bot:
        return self._bot


def _make_app(
    bot: MagicMock | None = None,
    settings: Settings | None = None,
) -> FastAPI:
    app = FastAPI()
    app.include_router(sentry.router)
    container = make_async_container(
        _MockProvider(
            bot=bot or MagicMock(),
            settings=settings or _make_settings(),
        ),
    )
    setup_dishka(container, app)
    return app


def _sign(body: bytes, secret: str = SECRET) -> str:
    import hashlib
    import hmac as _hmac
    return _hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
```

**Integration tests (HTTP-level via TestClient):**

| Test | Asserts |
|------|---------|
| `test_rejects_missing_signature` | 403 when no Sentry-Hook-Signature header |
| `test_rejects_wrong_signature` | 403 when signature doesn't match |
| `test_accepts_valid_signature` | 200 with correct HMAC |
| `test_skips_verification_if_no_secret` | 200 when `sentry_webhook_secret=""` |
| `test_ignores_non_triggered_action` | 200, bot.send_message NOT called |
| `test_sends_to_telegram_on_triggered` | 200, bot.send_message called with group_id + topic_id |
| `test_returns_200_if_topic_not_configured` | 200 when error_topic_group_id=0 |
| `test_returns_200_even_if_send_fails` | 200 when bot.send_message raises |

**Unit tests (`_format_alert` — direct function calls, no HTTP):**

| Test | Asserts |
|------|---------|
| `test_format_includes_title` | Output contains `<b>title</b>` |
| `test_format_fallback_title` | Empty title → "Sentry Alert" |
| `test_format_includes_rule_and_project` | Output contains rule name and project |
| `test_format_includes_sentry_url` | Output contains `<a href=` link |
| `test_format_minimal_fields` | All defaults → just "Sentry Alert" |

- [ ] **Step 1:** Create `tests/libs/api/__init__.py`
- [ ] **Step 2:** Write all tests in `tests/libs/api/test_sentry.py`
- [ ] **Step 3:** Run tests — verify they FAIL (module not found)
- [ ] **Step 4:** Implement `libs/api/routes/sentry.py` (full: models + verify + format + handler)
- [ ] **Step 5:** Run tests — verify all PASS
- [ ] **Step 6:** Commit: `feat: add Sentry webhook → Telegram error topic route`

---

## Task 4: Root-Level API Entry Point

**Files:**
- Create: `api_main.py` (root)
- Delete: `call_bot/api/main.py`
- Delete: `call_bot/api/routes/health.py`

### `api_main.py` content

Moved from `call_bot/api/main.py` with these changes:
1. Import health + sentry from `libs.api.routes` (not `call_bot.api.routes`)
2. Import unitalk from `call_bot.api.routes` (stays)
3. Include sentry router
4. Docstring updated for new module path

```python
"""Shared API entry point — FastAPI app factory.

Run: uvicorn api_main:create_app --factory --host 0.0.0.0 --port 8080
"""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import sentry_sdk
import structlog
from dishka import make_async_container
from dishka.integrations.fastapi import FastapiProvider, setup_dishka
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from call_bot.api.routes import unitalk
from call_bot.providers.call_state import CallStateProvider
from call_bot.providers.contact import ContactProvider
from call_bot.providers.trainee_card import TraineeCardProvider
from call_bot.providers.trainee_session import TraineeSessionProvider
from libs.api.routes import health, sentry
from libs.config import get_settings
from libs.logging_config import setup_logging
from libs.providers import get_libs_providers

logger = structlog.get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    logger.info("api_starting")
    settings = app.state.settings
    if settings.debug and settings.call.ngrok_auth_token:
        from call_bot.ngrok_tunnel import start_tunnel

        start_tunnel(
            port=settings.call.webhook_port,
            auth_token=settings.call.ngrok_auth_token,
            domain=settings.call.ngrok_domain,
        )
    yield
    if settings.debug and settings.call.ngrok_auth_token:
        from call_bot.ngrok_tunnel import stop_tunnel

        stop_tunnel()
    await app.state.dishka_container.close()
    logger.info("api_stopped")


def create_app() -> FastAPI:
    """App factory for ``uvicorn api_main:create_app --factory``."""
    settings = get_settings()
    setup_logging(json_logs=not settings.debug)
    if settings.sentry_dsn:
        sentry_sdk.init(
            dsn=settings.sentry_dsn,
            environment="development" if settings.debug else "production",
            send_default_pii=False,
        )

    app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None)
    app.state.settings = settings

    # Shared routes
    app.include_router(health.router)
    app.include_router(sentry.router)

    # Call-bot domain routes
    app.include_router(unitalk.router)

    @app.exception_handler(RequestValidationError)
    async def on_validation_error(
        request: Request, exc: RequestValidationError,
    ) -> JSONResponse:
        logger.error("webhook_validation_error", body=exc.body, errors=exc.errors())
        return JSONResponse(status_code=200, content={"ok": True})

    container = make_async_container(
        *get_libs_providers(),
        CallStateProvider(),
        TraineeSessionProvider(),
        ContactProvider(),
        TraineeCardProvider(),
        FastapiProvider(),
    )
    setup_dishka(container, app)

    return app
```

- [ ] **Step 1:** Create `api_main.py` at project root
- [ ] **Step 2:** Delete `call_bot/api/main.py`
- [ ] **Step 3:** Delete `call_bot/api/routes/health.py`
- [ ] **Step 4:** Update `tests/call_bot/api/test_app.py` — change `from call_bot.api.routes import health` → `from libs.api.routes import health`
- [ ] **Step 5:** Update `tests/call_bot/api/test_unitalk.py` — change `from call_bot.api.routes import health` → `from libs.api.routes import health`
- [ ] **Step 6:** Run `pytest tests/call_bot/api/ tests/libs/api/ -v` — verify all pass
- [ ] **Step 7:** Commit: `refactor: move FastAPI app to root api_main.py, health to libs`

---

## Task 5: Deployment Updates

**Files:**
- Modify: `deployment/call-bot/compose.yaml`
- Modify: `deployment/call-bot/Caddyfile`
- Modify: `.github/workflows/deploy.yml`

### compose.yaml changes

Rename service `webhook` → `api`, update command:
```yaml
# Before:
webhook:
    command: ["uvicorn", "call_bot.api.main:create_app", "--factory", ...]
# After:
api:
    command: ["uvicorn", "api_main:create_app", "--factory", ...]
```

Also update logging tag: `"bots-api"` (already correct), and Caddy `depends_on`:
```yaml
# Before:
depends_on:
    webhook:
# After:
depends_on:
    api:
```

### Caddyfile changes

```
# Before:
reverse_proxy webhook:8080
# After:
reverse_proxy api:8080
```

### deploy.yml changes

1. Replace `CALL__ERROR_TOPIC_ID` with shared settings, add new env vars:
```yaml
# Remove: CALL__ERROR_TOPIC_ID=${{ secrets.ERROR_TOPIC_ID }}
# Add:
SENTRY_WEBHOOK_SECRET=${{ secrets.SENTRY_WEBHOOK_SECRET }}
ERROR_TOPIC_GROUP_ID=${{ secrets.OWNER_GROUP_ID }}
ERROR_TOPIC_ID=${{ secrets.ERROR_TOPIC_ID }}
```
(`CALL__ERROR_TOPIC_ID` removed because `error_topic_id` was deleted from `CallBotConfig`. The new `ERROR_TOPIC_ID` maps to `Settings.error_topic_id`.)

2. Update service references:
```yaml
# Before: docker compose pull bot webhook
# After:  docker compose pull bot api

# Before: STATUS=$(docker compose ps webhook ...)
# After:  STATUS=$(docker compose ps api ...)

# Before: docker compose logs webhook --tail 50
# After:  docker compose logs api --tail 50

# Before: echo "Waiting for webhook..."
# After:  echo "Waiting for api..."
```

4. Add `SENTRY_WEBHOOK_SECRET` to required secrets list in comments.

- [ ] **Step 1:** Edit `deployment/call-bot/compose.yaml` — rename service, update command
- [ ] **Step 2:** Edit `deployment/call-bot/Caddyfile` — update reverse_proxy target
- [ ] **Step 3:** Edit `.github/workflows/deploy.yml` — update env vars + service references
- [ ] **Step 4:** Commit: `infra: rename webhook service → api, add Sentry webhook env vars`

---

## Task 6: Update Rules

**Files to update:**
- `.claude/rules/project-structure.md` — add `api_main.py`, `libs/api/`, remove `call_bot/api/main.py` and `call_bot/api/routes/health.py`
- `.claude/rules/main.md` — update webhook API section (new module path: `api_main.py`)
- `.claude/rules/error-handling.md` — add Sentry webhook route to error monitoring section
- `.claude/rules/dependency-injection.md` — update rule #14 (FastAPI path: `api_main.py`)

- [ ] **Step 1:** Update `project-structure.md`
- [ ] **Step 2:** Update `main.md`
- [ ] **Step 3:** Update `error-handling.md`
- [ ] **Step 4:** Update `dependency-injection.md`
- [ ] **Step 5:** Commit: `docs: update rules for Phase 51 API refactor`

---

## Scope

~50 lines new code (sentry route) + refactoring (move files). Full cycle: /lint → /test → /test-quality → /audit → /commit → /progress.

**Rules to update after:** `project-structure.md`, `main.md`, `error-handling.md`, `dependency-injection.md` (#14)

**Manual post-deploy steps:**
1. Add `SENTRY_WEBHOOK_SECRET` GitHub secret (generate a random string)
2. Sentry UI: Settings → Integrations → WebHooks → set URL to `https://bots-prod.duckdns.org/webhook/sentry`
3. Sentry UI: Alerts → New Alert Rule → "Send a notification via WebHooks" when issue is first seen
4. Test: trigger test error → verify message appears in Telegram error topic

---

## Pre-mortem: Fragility Notes

1. **Sentry payload format** — models use `extra="ignore"` + defaults, so unknown/changed fields won't break parsing. But if Sentry changes `web_url` or `title` field names, formatted message degrades to "Sentry Alert" with no link. Low severity — still delivers.

2. **HMAC body caching** — `_verify_sentry_secret` calls `request.body()` before FastAPI parses the Pydantic model. Starlette caches the body on first read, so both paths get the same bytes. If Starlette changes this behavior in a major version, verification would fail. Mitigated: Starlette body caching is well-documented behavior.

3. **Bot send_message in API process** — the API process creates its own Bot instance (separate from polling process). Both use the same token. Telegram allows this — multiple clients can use the same bot token concurrently. No conflict expected.
