# Phase 76a: Webapp Error Reporting Endpoint

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Accept frontend error reports from the Telegram Mini App via a rate-limited POST endpoint, log them via structlog so TelegramErrorHandler auto-forwards to the error Telegram topic.

**Architecture:** Single FastAPI endpoint with Telegram initData auth (reuses existing `get_telegram_user` dependency). In-memory TTLCache for per-user rate limiting (10 errors/min). No service layer — endpoint logs directly via `logger.error()`, which TelegramErrorHandler picks up automatically.

**Tech Stack:** FastAPI, Dishka DI, cachetools TTLCache, structlog, Pydantic

---

## File Structure

| Action | File | Responsibility |
|--------|------|---------------|
| Create | `call_bot/api/routes/webapp/error.py` | POST /api/webapp/error endpoint + rate limit |
| Modify | `call_bot/api/routes/webapp/schemas.py` | Add `ErrorReportRequest` Pydantic model |
| Modify | `call_bot/api/routes/webapp/__init__.py` | Register error router |
| Create | `tests/call_bot/api/webapp/test_error.py` | Endpoint tests (auth, happy path, rate limit) |
| Modify | `.claude/rules/project-structure.md` | Add error.py to file map |
| Modify | `.claude/rules/handlers.md` | Document webapp error endpoint |
| Create | `docs/call/system/error-reporting.md` | Business spec for error reporting |

---

### Task 1: Add ErrorReportRequest schema

**Files:**
- Modify: `call_bot/api/routes/webapp/schemas.py`
- Test: `tests/call_bot/api/webapp/test_schemas.py`

- [ ] **Step 1: Write failing test for ErrorReportRequest**

Add to end of `tests/call_bot/api/webapp/test_schemas.py`:

```python
class TestErrorReportRequest:
    def test_valid_full_payload(self) -> None:
        data = ErrorReportRequest(
            message="TypeError: Cannot read property 'x' of null",
            stack="at Object.<anonymous> (app.js:15:3)",
            url="https://example.com/webapp",
            contact_id=42,
        )
        assert data.message == "TypeError: Cannot read property 'x' of null"
        assert data.stack == "at Object.<anonymous> (app.js:15:3)"
        assert data.url == "https://example.com/webapp"
        assert data.contact_id == 42

    def test_valid_minimal_payload(self) -> None:
        data = ErrorReportRequest(message="Some error")
        assert data.message == "Some error"
        assert data.stack is None
        assert data.url is None
        assert data.contact_id is None

    def test_message_required(self) -> None:
        with pytest.raises(ValidationError):
            ErrorReportRequest()

    def test_message_max_length(self) -> None:
        with pytest.raises(ValidationError):
            ErrorReportRequest(message="x" * 2001)

    def test_stack_max_length(self) -> None:
        with pytest.raises(ValidationError):
            ErrorReportRequest(message="err", stack="x" * 10001)
```

Add import at top of the test file:

```python
from call_bot.api.routes.webapp.schemas import ErrorReportRequest
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m pytest tests/call_bot/api/webapp/test_schemas.py::TestErrorReportRequest -v`
Expected: FAIL — `ImportError: cannot import name 'ErrorReportRequest'`

- [ ] **Step 3: Implement ErrorReportRequest**

Add to end of `call_bot/api/routes/webapp/schemas.py`:

```python
class ErrorReportRequest(BaseModel):
    """POST /api/webapp/error request body."""

    message: str = Field(..., max_length=2000)
    stack: str | None = Field(None, max_length=10000)
    url: str | None = Field(None, max_length=2000)
    contact_id: int | None = None
```

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m pytest tests/call_bot/api/webapp/test_schemas.py::TestErrorReportRequest -v`
Expected: 5 PASSED

- [ ] **Step 5: Commit**

```bash
git add call_bot/api/routes/webapp/schemas.py tests/call_bot/api/webapp/test_schemas.py
git commit -m "feat: add ErrorReportRequest schema for webapp error reporting"
```

---

### Task 2: Create error endpoint + register route

**Files:**
- Create: `call_bot/api/routes/webapp/error.py`
- Modify: `call_bot/api/routes/webapp/__init__.py`
- Create: `tests/call_bot/api/webapp/test_error.py`

- [ ] **Step 1: Write failing tests**

Create `tests/call_bot/api/webapp/test_error.py`:

```python
"""Tests for webapp error reporting endpoint."""

import hashlib
import hmac
import json
import time
from unittest.mock import patch
from urllib.parse import quote

from dishka import Provider, Scope, make_async_container, provide
from dishka.integrations.fastapi import setup_dishka
from fastapi import FastAPI
from fastapi.testclient import TestClient

from call_bot.api.routes.webapp import router as webapp_router
from libs.config import Settings

BOT_TOKEN = "123456:ABC-DEF1234ghIkl-zyx57W2v1u123ew11"


def _make_init_data(user_id: int = 111222) -> str:
    user_obj = {"id": user_id, "first_name": "Test"}
    params: dict[str, str] = {
        "user": json.dumps(user_obj, separators=(",", ":")),
        "auth_date": str(int(time.time())),
        "query_id": "test",
    }
    data_check = "\n".join(f"{k}={v}" for k, v in sorted(params.items()))
    secret = hmac.new(b"WebAppData", BOT_TOKEN.encode(), hashlib.sha256).digest()
    h = hmac.new(secret, data_check.encode(), hashlib.sha256).hexdigest()
    params["hash"] = h
    return "&".join(f"{k}={quote(v)}" for k, v in params.items())


def _auth_header(user_id: int = 111222) -> dict[str, str]:
    return {"Authorization": f"tma {_make_init_data(user_id)}"}


class _SettingsProvider(Provider):
    scope = Scope.APP

    def __init__(self, settings: Settings) -> None:
        super().__init__()
        self._settings = settings

    @provide
    def settings(self) -> Settings:
        return self._settings


def _make_app() -> FastAPI:
    settings = Settings(
        bot_token=BOT_TOKEN,
        supabase_url="http://x",
        supabase_key="k",
        debug=True,
    )
    app = FastAPI()
    app.include_router(webapp_router)
    container = make_async_container(_SettingsProvider(settings))
    setup_dishka(container, app)
    return app


_VALID_BODY = {
    "message": "TypeError: Cannot read property 'x' of null",
    "stack": "at app.js:15:3",
    "url": "https://example.com/webapp",
    "contact_id": 42,
}

_RATE_LIMIT_CACHE = "call_bot.api.routes.webapp.error._rate_limit"


class TestErrorEndpoint:
    def test_accepts_valid_payload(self) -> None:
        app = _make_app()
        with TestClient(app, raise_server_exceptions=False) as client:
            resp = client.post(
                "/api/webapp/error",
                json=_VALID_BODY,
                headers=_auth_header(),
            )
        assert resp.status_code == 200
        assert resp.json() == {"ok": True}

    def test_accepts_minimal_payload(self) -> None:
        app = _make_app()
        with TestClient(app, raise_server_exceptions=False) as client:
            resp = client.post(
                "/api/webapp/error",
                json={"message": "Some error"},
                headers=_auth_header(),
            )
        assert resp.status_code == 200

    def test_401_without_auth(self) -> None:
        app = _make_app()
        with TestClient(app, raise_server_exceptions=False) as client:
            resp = client.post("/api/webapp/error", json=_VALID_BODY)
        assert resp.status_code == 401

    def test_422_missing_message(self) -> None:
        app = _make_app()
        with TestClient(app, raise_server_exceptions=False) as client:
            resp = client.post(
                "/api/webapp/error",
                json={"stack": "some stack"},
                headers=_auth_header(),
            )
        assert resp.status_code == 422

    def test_logs_webapp_error(self) -> None:
        """Verify logger.error is called with correct structured kwargs."""
        app = _make_app()
        with (
            TestClient(app, raise_server_exceptions=False) as client,
            patch("call_bot.api.routes.webapp.error.logger") as mock_logger,
        ):
            client.post(
                "/api/webapp/error",
                json=_VALID_BODY,
                headers=_auth_header(),
            )
        mock_logger.error.assert_called_once_with(
            "webapp_error",
            message=_VALID_BODY["message"],
            stack=_VALID_BODY["stack"],
            url=_VALID_BODY["url"],
            user_id=111222,
            contact_id=42,
        )

    def test_logs_none_optional_fields(self) -> None:
        """Verify None fields are passed to logger correctly."""
        app = _make_app()
        with (
            TestClient(app, raise_server_exceptions=False) as client,
            patch("call_bot.api.routes.webapp.error.logger") as mock_logger,
        ):
            client.post(
                "/api/webapp/error",
                json={"message": "err"},
                headers=_auth_header(),
            )
        mock_logger.error.assert_called_once_with(
            "webapp_error",
            message="err",
            stack=None,
            url=None,
            user_id=111222,
            contact_id=None,
        )


class TestErrorRateLimit:
    def test_allows_up_to_10_per_minute(self) -> None:
        app = _make_app()
        with TestClient(app, raise_server_exceptions=False) as client:
            for _ in range(10):
                resp = client.post(
                    "/api/webapp/error",
                    json=_VALID_BODY,
                    headers=_auth_header(),
                )
                assert resp.status_code == 200

            resp = client.post(
                "/api/webapp/error",
                json=_VALID_BODY,
                headers=_auth_header(),
            )
            assert resp.status_code == 429

    def test_rate_limit_per_user(self) -> None:
        """Different users have independent rate limits."""
        app = _make_app()
        with TestClient(app, raise_server_exceptions=False) as client:
            # Exhaust user 111222
            for _ in range(10):
                client.post(
                    "/api/webapp/error",
                    json=_VALID_BODY,
                    headers=_auth_header(111222),
                )

            # User 333444 should still be allowed
            resp = client.post(
                "/api/webapp/error",
                json=_VALID_BODY,
                headers=_auth_header(333444),
            )
            assert resp.status_code == 200
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `python -m pytest tests/call_bot/api/webapp/test_error.py -v`
Expected: FAIL — route not found (404) since endpoint doesn't exist yet

- [ ] **Step 3: Implement error endpoint**

Create `call_bot/api/routes/webapp/error.py`:

```python
"""Webapp error reporting endpoint."""

from __future__ import annotations

import structlog
from cachetools import TTLCache
from dishka.integrations.fastapi import DishkaRoute
from fastapi import APIRouter, Depends, HTTPException

from call_bot.api.routes.webapp.auth import get_telegram_user
from call_bot.api.routes.webapp.schemas import ErrorReportRequest, TelegramUser

logger = structlog.get_logger(__name__)

router = APIRouter(route_class=DishkaRoute)

# Per-user error count: user_id -> count, resets every 60s
_rate_limit: TTLCache[int, int] = TTLCache(maxsize=10_000, ttl=60)

_MAX_ERRORS_PER_MINUTE = 10

_get_user = Depends(get_telegram_user)


@router.post("/error")
async def report_error(
    body: ErrorReportRequest,
    user: TelegramUser = _get_user,
) -> dict[str, bool]:
    """Accept frontend error report, log it for TelegramErrorHandler."""
    count = _rate_limit.get(user.id, 0)
    if count >= _MAX_ERRORS_PER_MINUTE:
        raise HTTPException(status_code=429, detail="rate_limit_exceeded")

    _rate_limit[user.id] = count + 1

    logger.error(
        "webapp_error",
        message=body.message,
        stack=body.stack,
        url=body.url,
        user_id=user.id,
        contact_id=body.contact_id,
    )

    return {"ok": True}
```

- [ ] **Step 4: Register error router**

Modify `call_bot/api/routes/webapp/__init__.py`:

```python
"""Webapp API routes — Mini App endpoints."""

from fastapi import APIRouter

from call_bot.api.routes.webapp.error import router as error_router
from call_bot.api.routes.webapp.form import router as form_router

router = APIRouter(prefix="/api/webapp", tags=["webapp"])
router.include_router(form_router)
router.include_router(error_router)
```

- [ ] **Step 5: Run tests to verify they pass**

Run: `python -m pytest tests/call_bot/api/webapp/test_error.py -v`
Expected: 8 PASSED

- [ ] **Step 6: Run full webapp test suite**

Run: `python -m pytest tests/call_bot/api/webapp/ -v`
Expected: all tests pass (existing form tests + new error tests)

- [ ] **Step 7: Commit**

```bash
git add call_bot/api/routes/webapp/error.py call_bot/api/routes/webapp/__init__.py tests/call_bot/api/webapp/test_error.py
git commit -m "feat: POST /api/webapp/error endpoint with rate limiting"
```

---

### Task 3: Update rules and specs

**Files:**
- Modify: `.claude/rules/project-structure.md`
- Modify: `.claude/rules/handlers.md`
- Create: `docs/call/system/error-reporting.md`

- [ ] **Step 1: Update project-structure.md**

In the `call_bot/api/routes/webapp/` section, add after `form.py` line:

```
        error.py               # POST /api/webapp/error — frontend error reporting, rate-limited
```

In the `tests/call_bot/api/webapp/` section, add after `test_form.py` line:

```
      test_error.py            # Error reporting endpoint tests (auth, rate limit, payload)
```

- [ ] **Step 2: Update handlers.md**

Add at end of handlers.md (before any trailing newline), a new item #25:

```
25. **POST /api/webapp/error** — frontend error reporting. Accepts `ErrorReportRequest(message, stack?, url?, contact_id?)`. Auth via `get_telegram_user` (same as form). Rate limit: 10 errors/min per user via in-memory `TTLCache[int, int](maxsize=10_000, ttl=60)`. Logs `logger.error("webapp_error", ...)` → TelegramErrorHandler auto-forwards to error topic. No service layer — endpoint logs directly
```

- [ ] **Step 3: Create error-reporting spec**

Create `docs/call/system/error-reporting.md`:

```markdown
# Error Reporting

## Backend (TelegramErrorHandler)
- All `logger.error()` and `logger.critical()` calls auto-forwarded to Telegram error forum topic
- HTML formatting, 4000-char limit, duplicate suppression
- Setup in both `main.py` (bot process) and `api_main.py` (webhook/API process)

## Webapp Error Endpoint
- **POST /api/webapp/error** — accepts frontend JS error reports
- Auth: Telegram initData HMAC validation (same as form endpoints)
- Rate limit: 10 errors/min per user (in-memory TTLCache, 60s TTL)
- Payload: `{message: str, stack?: str, url?: str, contact_id?: int}`
- Response: `{"ok": true}` (200) or `{"detail": "rate_limit_exceeded"}` (429)
- Logging: `logger.error("webapp_error", message=..., stack=..., user_id=..., contact_id=...)`
- TelegramErrorHandler picks up the log and sends to error topic automatically

## Frontend Reporter (W11)
- `webapp/src/api/error.js` — `reportError(message, stack)` via fetch POST
- Connected to `window.onerror` + `unhandledrejection` listeners in `app.js`
- 5-second deduplication (same message), fire-and-forget
- Includes `contact_id` from URL params
```

- [ ] **Step 4: Commit**

```bash
git add .claude/rules/project-structure.md .claude/rules/handlers.md docs/call/system/error-reporting.md
git commit -m "docs: Phase 76a — error reporting endpoint rules and specs"
```
