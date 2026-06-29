# Phase 45: FastAPI Webhook Service

## Goal
Replace aiohttp webhook server with FastAPI. Separate the webhook API into its own process (bot = polling only, API = uvicorn). Move models to canonical locations.

## Architecture Decisions

### 1. Separate process
Bot runs `dp.start_polling(bot)`. API runs `uvicorn call_bot.api.main:create_app --factory`. Both share Redis + Supabase via separate connections. Bot no longer starts webhook server.

**Why:** Decouples bot lifecycle from webhook lifecycle. Bot restart doesn't drop webhooks. API can scale independently. Cleaner main.py.

### 2. Dishka + FastAPI integration
- `DishkaRoute` on `APIRouter` — auto-injection without `@inject` per handler (equivalent to `auto_inject=True` in aiogram)
- `FastapiProvider()` in container — provides `Request` access to Dishka
- `setup_dishka(container, app)` — wires middleware
- Lifespan closes container on shutdown

### 3. FastAPI-idiomatic request handling
- **Pydantic body param** — `CallEndPayload` as body type. FastAPI auto-parses JSON and validates. No manual `await request.json()` or `model_validate()`.
- **Secret verification via `Depends()`** — `_verify_secret` dependency raises `HTTPException(403)`. Extracted from handler body.
- **`_parse_meta()` helper** — extracts `contact_id, telegram_id` from meta string. Keeps handler thin.

### 4. Model moves (project convention alignment)
- `call_bot/services/results.py` → `call_bot/models/import_result.py` — frozen dataclass results belong in `models/` (matches `CardData`, `ContactState`)
- `call_bot/webhook/models.py` → `call_bot/models/unitalk.py` — Pydantic models used by both API and services (`UnitalkService`, `CallPollerService`)

### 5. No new service layer for webhook
The webhook handler is thin (verify → parse → store → render). No domain logic. Creating a `WebhookService` would be an unnecessary abstraction (patterns.md #3: "No unnecessary patterns").

### 6. Keep aiohttp in deps
aiogram depends on aiohttp internally. We stop using aiohttp directly but don't remove it from `pyproject.toml`.

### 7. Fix webhook lang — save trainee language in Redis
Current bug: webhook hardcodes `_lang_var.set("ru")` — uzbek-speaking trainee gets russian card after webhook.
Fix: save `lang` in `RedisCallState.set_calling()`, read it in webhook before render.
- `ContactState` gets `lang: str = "ru"` field
- `set_calling()` gets `lang` param, saves to JSON blob
- `set_result()`/`set_error()`/`prepare_retry()` preserve `lang` from existing blob
- `on_call`/`on_retry` pass `lang=_lang_var.get()` to `set_calling()`
- Webhook reads `data.call_state.lang` instead of hardcoded `"ru"`
- Poller already has this — passes `lang` via `ensure_polling()` param

## Target File Structure

```
call_bot/api/
  __init__.py
  main.py                    # create_app() factory + lifespan + Dishka container
  routes/
    __init__.py
    unitalk.py               # POST /webhook/unitalk — CALL_END handler
    health.py                # GET /health — liveness probe
call_bot/models/
  import_result.py           # ImportResult(frozen dataclass) — moved from services/results.py
  unitalk.py                 # CallData, CallEndPayload, HistoryCallEntry — moved from webhook/models.py
```

## Chunks

### Chunk 1: Dependencies + model moves (no behavior change)

**Task 1.1: Add FastAPI + uvicorn to pyproject.toml**
```toml
# Add to [project.dependencies]
"fastapi>=0.115",
"uvicorn[standard]>=0.34",
```
Run `uv lock` after.

**Task 1.2: Move `services/results.py` → `models/import_result.py`**
- Create `call_bot/models/import_result.py` with `ImportResult` (copy verbatim)
- Delete `call_bot/services/results.py`
- Update imports in production code:
  - `call_bot/services/import_service.py` — `from call_bot.models.import_result import ImportResult`
  - `call_bot/services/protocols.py` — `from call_bot.models.import_result import ImportResult` (TYPE_CHECKING)
- Update imports in tests:
  - `tests/services/test_results.py` (or delete — it tests a 3-field frozen dataclass, covered by import_service tests)
  - `tests/services/test_import_service.py`
  - `tests/scenarios/test_topic_flow.py`
  - `tests/test_integration_smoke.py`
  - `tests/features/topic/test_handlers.py`

**Task 1.3: Move `webhook/models.py` → `models/unitalk.py`**
- Create `call_bot/models/unitalk.py` with `CallData`, `CallEndPayload`, `HistoryCallEntry` (copy verbatim, no renames)
- Update imports in production code:
  - `call_bot/webhook/unitalk.py` — `from call_bot.models.unitalk import CallEndPayload`
  - `call_bot/services/protocols.py` — `from call_bot.models.unitalk import HistoryCallEntry` (TYPE_CHECKING)
  - `call_bot/services/unitalk_service.py` — `from call_bot.models.unitalk import HistoryCallEntry`
- Update imports in tests:
  - `tests/webhook/test_models.py`
  - `tests/services/test_call_poller.py`
- **Don't delete** `call_bot/webhook/models.py` yet — still imported by `webhook/unitalk.py` until Chunk 3

**Verification:** all existing tests pass, `ruff check`, `mypy` clean.

---

### Chunk 2: FastAPI app + routes

**Task 2.1: Create `call_bot/api/__init__.py`** (empty)

**Task 2.2: Create `call_bot/api/routes/__init__.py`** (empty)

**Task 2.3: Create `call_bot/api/routes/health.py`**
```python
"""Health check endpoint."""

from fastapi import APIRouter

router = APIRouter()


@router.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}
```

**Task 2.4: Create `call_bot/api/routes/unitalk.py`**

```python
"""Unitalk CALL_END webhook handler."""

import hmac

import structlog
from aiogram import Bot
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from dishka.integrations.fastapi import DishkaRoute, FromDishka

from call_bot.features.trainee.render import render_card
from call_bot.models.unitalk import CallEndPayload
from call_bot.repositories.redis_call_state import RedisCallState
from call_bot.repositories.redis_session import RedisTraineeSession
from call_bot.services.protocols import CardDataFetcher
from libs.common.notify_error import notify_error_topic
from libs.config import Settings
from libs.i18n import _lang_var

logger = structlog.get_logger(__name__)

router = APIRouter(route_class=DishkaRoute)


def _parse_meta(meta: str) -> tuple[int, int] | None:
    """Parse 'contact_id:telegram_id' from Unitalk meta string."""
    parts = meta.split(":", 1)
    if len(parts) != 2:
        return None
    try:
        return int(parts[0]), int(parts[1])
    except ValueError:
        return None


async def _verify_secret(
    request: Request, settings: FromDishka[Settings],
) -> None:
    """Dependency: reject requests with wrong/missing webhook secret."""
    secret = request.headers.get("X-Webhook-Secret", "")
    if not hmac.compare_digest(secret, settings.call.unitalk_webhook_secret):
        raise HTTPException(status_code=403)


@router.post("/webhook/unitalk", dependencies=[Depends(_verify_secret)])
async def handle_call_end(
    payload: CallEndPayload,  # FastAPI auto-parses JSON + validates
    call_state: FromDishka[RedisCallState],
    session: FromDishka[RedisTraineeSession],
    card_fetcher: FromDishka[CardDataFetcher],
    bot: FromDishka[Bot],
    settings: FromDishka[Settings],
) -> Response:
    # 1. Ignore non-CALL_END events
    logger.info("webhook_received", webhook_event=payload.event)
    if payload.event != "CALL_END":
        return Response(status_code=200)

    # 2. Parse meta
    ids = _parse_meta(payload.call.meta)
    if not ids:
        logger.warning("invalid_meta", meta=payload.call.meta)
        return Response(status_code=200)
    contact_id, telegram_id = ids

    logger.info(
        "webhook_call_end",
        contact_id=contact_id,
        telegram_id=telegram_id,
        unitalk_id=payload.call.id,
        unitalk_state=payload.call.state,
        seconds_talk=payload.call.seconds_talk,
    )

    # 3. Store result in RedisCallState
    try:
        await call_state.set_result(
            telegram_id=telegram_id,
            contact_id=contact_id,
            result=payload.call.state,
            seconds_talk=payload.call.seconds_talk,
        )
    except Exception:
        logger.exception(
            "webhook_store_failed",
            telegram_id=telegram_id,
            contact_id=contact_id,
            unitalk_state=payload.call.state,
        )
        await notify_error_topic(
            bot,
            settings.call.topic_group_id,
            settings.call.error_topic_id,
            f"Webhook store_result failed: contact_id={contact_id}, "
            f"telegram_id={telegram_id}, state={payload.call.state}",
        )
        return Response(status_code=200)

    logger.info("webhook_result_stored", contact_id=contact_id, unitalk_state=payload.call.state)

    # 4. Render card immediately (best-effort)
    try:
        data = await card_fetcher.get_card_data(telegram_id, contact_id)
        _lang_var.set(data.call_state.lang)  # restore trainee's language from Redis
        await render_card(bot, telegram_id, data, session)
    except Exception:
        logger.exception("webhook_render_failed", telegram_id=telegram_id)

    return Response(status_code=200)
```

What FastAPI does automatically (vs aiohttp manual code):
- **JSON parsing** — `payload: CallEndPayload` in signature → FastAPI parses body and validates via Pydantic
- **Secret verification** — `Depends(_verify_secret)` → runs before handler, raises `HTTPException(403)`
- **DI** — `FromDishka[Type]` instead of `request.app["key"]`
- **`DishkaRoute`** on router — auto-injection, no `@inject` decorator needed
- **`_parse_meta()`** — meta parsing extracted into pure function, testable independently

**Task 2.5: Create `call_bot/api/main.py`**

```python
"""FastAPI webhook service — app factory + lifespan."""

from contextlib import asynccontextmanager
from collections.abc import AsyncIterator

import structlog
from fastapi import FastAPI
from dishka import make_async_container
from dishka.integrations.fastapi import FastapiProvider, setup_dishka

from call_bot.api.routes import health, unitalk
from call_bot.providers.call_state import CallStateProvider
from call_bot.providers.contact import ContactProvider
from call_bot.providers.trainee_card import TraineeCardProvider
from call_bot.providers.trainee_session import TraineeSessionProvider
from libs.config import get_settings
from libs.logging_config import setup_logging
from libs.providers import get_libs_providers

logger = structlog.get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    logger.info("api_starting")
    yield
    await app.state.dishka_container.close()
    logger.info("api_stopped")


def create_app() -> FastAPI:
    """App factory for ``uvicorn call_bot.api.main:create_app --factory``."""
    settings = get_settings()
    setup_logging(json_logs=not settings.debug)

    app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None)
    app.include_router(unitalk.router)
    app.include_router(health.router)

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

Design notes:
- **Minimal provider set** — InfraProvider (Settings, Bot, Redis, Supabase) + 4 domain providers (CallState, TraineeSession, Contact, TraineeCard). No BatchProvider, ImportProvider, OcrProvider, etc.
- **`docs_url=None, redoc_url=None`** — internal service, no Swagger UI needed
- **Lifespan** closes Dishka container (which closes Redis, httpx clients, etc.)
- **No `if __name__ == "__main__"`** — run via `uvicorn call_bot.api.main:create_app --factory`

**Verification:** start the app with `uvicorn call_bot.api.main:create_app --factory --port 8080`, hit `/health`, verify 200.

---

### Chunk 3: Update bot main.py + delete old webhook

**Task 3.1: Simplify `main.py`**
Remove:
- `from call_bot.webhook.server import create_webhook_app, run_webhook_server`
- `call_state`, `session`, `reader` resolution for webhook
- `create_webhook_app(...)` call
- `run_webhook_server(...)` call
- `webhook_runner.cleanup()` from shutdown

Keep:
- Poller-related startup (`restore_active_pollers()`) — poller gets its deps via Dishka internally

After cleanup, main.py `main()`:
```python
async def main() -> None:
    settings = get_settings()
    setup_logging(json_logs=not settings.debug)
    logger.info("bot_starting")

    container = make_async_container(*get_libs_providers(), *get_all_providers())
    storage = await container.get(RedisStorage)
    bot = await container.get(Bot)

    dp = create_dp(storage=storage, notify=_notify_errors)
    setup_dishka(container=container, router=dp, auto_inject=True)

    # --- Lifecycle hooks ---
    lifecycle = LifecycleManager()
    lifecycle.register(BotInfoHook())
    lifecycle.register(MenuMessageHook())
    # ... dev hooks ...

    async def _on_startup(bot: Bot, **_: object) -> None:
        await lifecycle.startup(bot, settings)
        poller_service = await container.get(CallPollerService)
        await poller_service.restore_active_pollers()

    async def _on_shutdown(bot: Bot, **_: object) -> None:
        await lifecycle.shutdown(bot, settings)

    dp.startup.register(_on_startup)
    dp.shutdown.register(_on_shutdown)

    try:
        await dp.start_polling(bot)
    finally:
        for coro, label in [
            (container.close(), "container_close"),
            (bot.session.close(), "bot_session_close"),
        ]:
            try:
                await coro
            except Exception:
                logger.exception("shutdown_error", step=label)
        logger.info("bot_stopping")
```

No more `webhook_runner.cleanup()` in finally block.

**Task 3.2: Delete `call_bot/webhook/` directory**
- `call_bot/webhook/__init__.py`
- `call_bot/webhook/models.py` (already moved to `models/unitalk.py` in Chunk 1)
- `call_bot/webhook/unitalk.py` (replaced by `api/routes/unitalk.py`)
- `call_bot/webhook/server.py` (replaced by `api/main.py`)

**Verification:** bot starts with `python main.py`, polls successfully, no webhook server.

---

### Chunk 4: Rewrite tests

**Task 4.1: Create `tests/api/__init__.py`** (empty)

**Task 4.2: Rewrite webhook handler tests → `tests/api/test_unitalk.py`**

Use FastAPI `TestClient` (sync, httpx-based). Key pattern:

```python
from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi.testclient import TestClient

from call_bot.api.main import create_app
# ... or build a test app with overridden Dishka container

SECRET = "test-secret"

@pytest.fixture
def mock_deps():
    """Create mock dependencies for webhook tests."""
    return {
        "call_state": AsyncMock(),
        "session": AsyncMock(),
        "reader": AsyncMock(),
        "bot": MagicMock(),
        "settings": _make_settings(),
    }

@pytest.fixture
def client(mock_deps):
    """FastAPI TestClient with mocked Dishka container."""
    app = _create_test_app(mock_deps)
    with TestClient(app) as c:
        yield c
```

For Dishka test overrides — use `TestProvider(Provider)` that provides mocks, then `make_async_container(TestProvider(...))`. Same pattern as Dishka docs show.

Test scenarios to port (same as current):
1. `test_rejects_missing_secret` — 403
2. `test_rejects_wrong_secret` — 403
3. `test_accepts_correct_secret` — 200
4. `test_stores_result_in_call_state` — set_result called with correct args
5. `test_stores_busy_state` — result="BUSY"
6. `test_stores_noanswer_state` — result="NOANSWER"
7. `test_renders_card_after_result` — render_card called
8. `test_ignores_non_call_end_event` — 200, no set_result
9. `test_returns_400_for_malformed_json` — 400
10. `test_returns_200_for_invalid_meta_format` — 200, no set_result
11. `test_returns_200_even_if_store_fails` — 200 despite Redis error
12. `test_notifies_error_topic_on_store_failure` — bot.send_message called
13. `test_stores_result_even_if_render_fails` — set_result called despite render error

**Task 4.3: Rewrite server tests → `tests/api/test_app.py`**

```python
def test_health_endpoint(client):
    resp = client.get("/health")
    assert resp.status_code == 200

def test_webhook_route_exists(client):
    resp = client.post("/webhook/unitalk", ...)
    assert resp.status_code != 404
```

**Task 4.4: Delete `tests/webhook/`**
- `tests/webhook/__init__.py`
- `tests/webhook/test_models.py` → move to `tests/models/test_unitalk_models.py` (just update import path)
- `tests/webhook/test_unitalk_handler.py` → replaced by `tests/api/test_unitalk.py`
- `tests/webhook/test_server.py` → replaced by `tests/api/test_app.py`

**Verification:** all tests pass, including scenario tests.

---

### Chunk 5: Rules update

**Task 5.1: Update `project-structure.md`**
- Remove `call_bot/webhook/` section entirely
- Add `call_bot/api/` section with main.py, routes/unitalk.py, routes/health.py
- Move `models/unitalk.py` from webhook to models section
- Add `models/import_result.py`
- Remove `services/results.py`

**Task 5.2: Update `main.md`**
- Remove "webhook server" from boot order description
- Remove `webhook_runner` from shutdown
- Add note: webhook API is separate process (`call_bot/api/main.py`)

**Task 5.3: Update `handlers.md`**
- Rule #13 (Webhook handler): update from "aiohttp `web.Request`" to "FastAPI `Request` with Dishka DI"

**Task 5.4: Update `dependency-injection.md`**
- Add note about FastAPI Dishka integration: `DishkaRoute`, `FastapiProvider()`, `FromDishka[Type]`
- Remove `TelegramErrorMiddleware` reference to webhook (it's separate now)

## Import Change Summary

| Old import | New import |
|---|---|
| `from call_bot.services.results import ImportResult` | `from call_bot.models.import_result import ImportResult` |
| `from call_bot.webhook.models import CallEndPayload` | `from call_bot.models.unitalk import CallEndPayload` |
| `from call_bot.webhook.models import CallData` | `from call_bot.models.unitalk import CallData` |
| `from call_bot.webhook.models import HistoryCallEntry` | `from call_bot.models.unitalk import HistoryCallEntry` |
| `from call_bot.webhook.server import create_webhook_app, run_webhook_server` | *(deleted — no replacement)* |

Files with `ImportResult` imports to update: `import_service.py`, `protocols.py`, `test_results.py`, `test_import_service.py`, `test_topic_flow.py`, `test_integration_smoke.py`, `test_handlers.py` (topic)

Files with `HistoryCallEntry` imports to update: `unitalk_service.py`, `protocols.py`, `test_call_poller.py`

## Risk Assessment

| Risk | Mitigation |
|---|---|
| Bot and API share Redis — race between poller and webhook | Already handled: poller checks `has_result()` before each poll cycle |
| API process needs its own Bot instance | Bot is stateless HTTP wrapper — safe to create separately |
| `render_card` imported from `features/trainee/` in API | Acceptable cross-layer ref — pure function, no framework state |
| Existing tests use aiohttp TestClient/TestServer | Full rewrite to FastAPI TestClient — same scenarios |
