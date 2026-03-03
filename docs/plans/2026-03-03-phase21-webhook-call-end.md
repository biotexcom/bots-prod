# Phase 21: Webhook — CALL_END from Unitalk — Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Receive Unitalk CALL_END webhooks via aiohttp server, auto-update manager dialog in real-time via BgManagerFactory.

**Architecture:** aiohttp HTTP server runs alongside Telegram polling (non-blocking). Webhook writes call results to Redis hash (`webhook:call_results:{telegram_id}`). BgManagerFactory triggers dialog redraw. Dialog getters merge results from Redis into FSM batch. Manual Reached/Not Reached buttons remain as fallback.

**Tech Stack:** aiohttp, redis.asyncio, aiogram-dialog BgManagerFactory, Pydantic v2

**Design doc:** `docs/plans/2026-03-03-phase21-webhook-call-end-design.md`

---

### Task 1: Config — add webhook_port

**Files:**
- Modify: `call_bot/config.py`
- Modify: `.env`
- Modify: `.env.test`
- Test: `tests/test_config.py` (if exists, verify field)

**Step 1: Add webhook_port to Settings**

In `call_bot/config.py`, add field to `Settings` class after `unitalk_webhook_secret`:

```python
webhook_port: int = 8080
```

**Step 2: Add to .env files**

Add to both `.env` and `.env.test`:
```
WEBHOOK_PORT=8080
```

**Step 3: Verify**

Run: `python -c "from call_bot.config import get_settings; s = get_settings(); print(s.webhook_port)"`
Expected: `8080`

**Step 4: Commit**

```bash
git add call_bot/config.py .env .env.test
git commit -m "feat(config): add webhook_port setting"
```

---

### Task 2: WebhookResultStore — Redis hash service

**Files:**
- Create: `call_bot/services/webhook_result_store.py`
- Test: `tests/services/test_webhook_result_store.py`

**Step 1: Write the failing test**

Create `tests/services/test_webhook_result_store.py`:

```python
"""Tests for WebhookResultStore — Redis hash for call results."""

import pytest
from fakeredis.aioredis import FakeRedis

from call_bot.services.webhook_result_store import CallResult, WebhookResultStore


@pytest.fixture
def redis() -> FakeRedis:
    return FakeRedis()


@pytest.fixture
def store(redis: FakeRedis) -> WebhookResultStore:
    return WebhookResultStore(redis)


class TestStoreResult:
    @pytest.mark.asyncio
    async def test_stores_and_retrieves(self, store: WebhookResultStore) -> None:
        await store.store_result(
            telegram_id=111,
            contact_id=42,
            call_state="reached",
            seconds_talk=9,
        )
        results = await store.get_results(telegram_id=111)
        assert 42 in results
        assert results[42] == CallResult(call_state="reached", seconds_talk=9)

    @pytest.mark.asyncio
    async def test_multiple_contacts(self, store: WebhookResultStore) -> None:
        await store.store_result(111, 42, "reached", 9)
        await store.store_result(111, 43, "not_reached", 0)
        results = await store.get_results(111)
        assert len(results) == 2
        assert results[42].call_state == "reached"
        assert results[43].call_state == "not_reached"

    @pytest.mark.asyncio
    async def test_empty_when_no_results(self, store: WebhookResultStore) -> None:
        results = await store.get_results(telegram_id=999)
        assert results == {}

    @pytest.mark.asyncio
    async def test_different_managers_isolated(
        self, store: WebhookResultStore
    ) -> None:
        await store.store_result(111, 42, "reached", 9)
        await store.store_result(222, 42, "not_reached", 0)
        r1 = await store.get_results(111)
        r2 = await store.get_results(222)
        assert r1[42].call_state == "reached"
        assert r2[42].call_state == "not_reached"


class TestConsumeResults:
    @pytest.mark.asyncio
    async def test_returns_and_deletes_all(
        self, store: WebhookResultStore
    ) -> None:
        await store.store_result(111, 42, "reached", 9)
        await store.store_result(111, 43, "not_reached", 0)
        results = await store.consume_results(111)
        assert len(results) == 2
        # Verify deleted
        remaining = await store.get_results(111)
        assert remaining == {}

    @pytest.mark.asyncio
    async def test_empty_returns_empty(self, store: WebhookResultStore) -> None:
        results = await store.consume_results(999)
        assert results == {}
```

**Step 2: Run test to verify it fails**

Run: `pytest tests/services/test_webhook_result_store.py -v`
Expected: FAIL — module not found

**Step 3: Install fakeredis if needed**

Run: `pip install fakeredis[lua]`

**Step 4: Write implementation**

Create `call_bot/services/webhook_result_store.py`:

```python
"""Webhook result store — Redis hash for pending call results."""

import json
from dataclasses import dataclass

from redis.asyncio import Redis


@dataclass(frozen=True, slots=True)
class CallResult:
    """Call result from Unitalk webhook."""

    call_state: str  # "reached" or "not_reached"
    seconds_talk: int


_KEY_PREFIX = "webhook:call_results"
_TTL_SECONDS = 3600  # 1 hour safety net


class WebhookResultStore:
    """Redis hash store for pending webhook call results.

    Key: webhook:call_results:{telegram_id}
    Field: contact_id
    Value: JSON-encoded CallResult
    """

    __slots__ = ("_redis",)

    def __init__(self, redis: Redis) -> None:
        self._redis = redis

    async def store_result(
        self,
        telegram_id: int,
        contact_id: int,
        call_state: str,
        seconds_talk: int,
    ) -> None:
        """Store a call result for a manager's contact."""
        key = f"{_KEY_PREFIX}:{telegram_id}"
        value = json.dumps({"call_state": call_state, "seconds_talk": seconds_talk})
        await self._redis.hset(key, str(contact_id), value)
        await self._redis.expire(key, _TTL_SECONDS)

    async def get_results(self, telegram_id: int) -> dict[int, CallResult]:
        """Get all pending results for a manager (non-destructive)."""
        key = f"{_KEY_PREFIX}:{telegram_id}"
        raw = await self._redis.hgetall(key)
        return {
            int(k): CallResult(**json.loads(v))
            for k, v in raw.items()
        }

    async def consume_results(self, telegram_id: int) -> dict[int, CallResult]:
        """Get and delete all pending results for a manager."""
        key = f"{_KEY_PREFIX}:{telegram_id}"
        raw = await self._redis.hgetall(key)
        if not raw:
            return {}
        await self._redis.delete(key)
        return {
            int(k): CallResult(**json.loads(v))
            for k, v in raw.items()
        }
```

**Step 5: Run tests**

Run: `pytest tests/services/test_webhook_result_store.py -v`
Expected: all PASS

**Step 6: Commit**

```bash
git add call_bot/services/webhook_result_store.py tests/services/test_webhook_result_store.py
git commit -m "feat: add WebhookResultStore for Redis call results"
```

---

### Task 3: CallEndPayload — Pydantic models for webhook JSON

**Files:**
- Create: `call_bot/webhook/__init__.py`
- Create: `call_bot/webhook/models.py`
- Test: `tests/webhook/test_models.py`

**Step 1: Create webhook package**

Create `call_bot/webhook/__init__.py` (empty file).

**Step 2: Write the failing test**

Create `tests/webhook/__init__.py` (empty) and `tests/webhook/test_models.py`:

```python
"""Tests for webhook Pydantic models."""

import pytest
from pydantic import ValidationError

from call_bot.webhook.models import CallEndPayload


VALID_PAYLOAD = {
    "event": "CALL_END",
    "call": {
        "id": 1091944,
        "state": "ANSWER",
        "meta": "123:456789",
        "from": "380505557182",
        "to": ["10000"],
        "secondsFullTime": 19,
        "secondsTalk": 9,
        "source": "API_CALL",
        "direction": "OUT",
    },
}


class TestCallEndPayload:
    def test_parses_valid_payload(self) -> None:
        payload = CallEndPayload.model_validate(VALID_PAYLOAD)
        assert payload.event == "CALL_END"
        assert payload.call.state == "ANSWER"
        assert payload.call.meta == "123:456789"
        assert payload.call.seconds_talk == 9
        assert payload.call.seconds_full_time == 19
        assert payload.call.call_from == "380505557182"
        assert payload.call.to == ["10000"]

    def test_rejects_missing_event(self) -> None:
        data = {**VALID_PAYLOAD}
        del data["event"]
        with pytest.raises(ValidationError):
            CallEndPayload.model_validate(data)

    def test_rejects_missing_call(self) -> None:
        data = {**VALID_PAYLOAD}
        del data["call"]
        with pytest.raises(ValidationError):
            CallEndPayload.model_validate(data)

    def test_rejects_missing_meta(self) -> None:
        data = {**VALID_PAYLOAD, "call": {**VALID_PAYLOAD["call"]}}
        del data["call"]["meta"]
        with pytest.raises(ValidationError):
            CallEndPayload.model_validate(data)
```

**Step 3: Run test to verify it fails**

Run: `pytest tests/webhook/test_models.py -v`
Expected: FAIL — module not found

**Step 4: Write implementation**

Create `call_bot/webhook/models.py`:

```python
"""Pydantic models for Unitalk webhook payloads."""

from pydantic import BaseModel, ConfigDict, Field


class CallData(BaseModel):
    """Call data from Unitalk CALL_END webhook."""

    model_config = ConfigDict(frozen=True, populate_by_name=True)

    id: int
    state: str
    meta: str
    call_from: str = Field(alias="from")
    to: list[str]
    seconds_full_time: int = Field(alias="secondsFullTime")
    seconds_talk: int = Field(alias="secondsTalk")
    source: str
    direction: str


class CallEndPayload(BaseModel):
    """Top-level Unitalk webhook payload."""

    model_config = ConfigDict(frozen=True)

    event: str
    call: CallData
```

**Step 5: Run tests**

Run: `pytest tests/webhook/test_models.py -v`
Expected: all PASS

**Step 6: Commit**

```bash
git add call_bot/webhook/ tests/webhook/
git commit -m "feat: add Pydantic models for Unitalk webhook"
```

---

### Task 4: Webhook handler — handle_call_end

**Files:**
- Create: `call_bot/webhook/unitalk.py`
- Test: `tests/webhook/test_unitalk_handler.py`

**Step 1: Write the failing tests**

Create `tests/webhook/test_unitalk_handler.py`:

```python
"""Tests for Unitalk webhook handler."""

from unittest.mock import AsyncMock, MagicMock

import pytest
from aiohttp import web
from aiohttp.test_utils import AioHTTPTestCase, TestClient, TestServer

from call_bot.webhook.unitalk import create_unitalk_routes

VALID_PAYLOAD = {
    "event": "CALL_END",
    "call": {
        "id": 1091944,
        "state": "ANSWER",
        "meta": "42:111222",
        "from": "380505557182",
        "to": ["10000"],
        "secondsFullTime": 19,
        "secondsTalk": 9,
        "source": "API_CALL",
        "direction": "OUT",
    },
}

SECRET = "test-secret"


def _make_app(
    result_store: AsyncMock | None = None,
    bg_factory: MagicMock | None = None,
    bot: MagicMock | None = None,
) -> web.Application:
    app = web.Application()
    app["webhook_secret"] = SECRET
    app["result_store"] = result_store or AsyncMock()
    app["bg_factory"] = bg_factory or MagicMock()
    app["bot"] = bot or MagicMock()
    create_unitalk_routes(app)
    return app


class TestWebhookSecretVerification:
    @pytest.mark.asyncio
    async def test_rejects_missing_secret(self) -> None:
        app = _make_app()
        async with TestClient(TestServer(app)) as client:
            resp = await client.post("/webhook/unitalk", json=VALID_PAYLOAD)
            assert resp.status == 403

    @pytest.mark.asyncio
    async def test_rejects_wrong_secret(self) -> None:
        app = _make_app()
        async with TestClient(TestServer(app)) as client:
            resp = await client.post(
                "/webhook/unitalk",
                json=VALID_PAYLOAD,
                headers={"X-Webhook-Secret": "wrong"},
            )
            assert resp.status == 403

    @pytest.mark.asyncio
    async def test_accepts_correct_secret(self) -> None:
        app = _make_app()
        async with TestClient(TestServer(app)) as client:
            resp = await client.post(
                "/webhook/unitalk",
                json=VALID_PAYLOAD,
                headers={"X-Webhook-Secret": SECRET},
            )
            assert resp.status == 200


class TestCallEndProcessing:
    @pytest.mark.asyncio
    async def test_stores_reached_result(self) -> None:
        store = AsyncMock()
        app = _make_app(result_store=store)
        async with TestClient(TestServer(app)) as client:
            resp = await client.post(
                "/webhook/unitalk",
                json=VALID_PAYLOAD,
                headers={"X-Webhook-Secret": SECRET},
            )
            assert resp.status == 200
            store.store_result.assert_awaited_once_with(
                telegram_id=111222,
                contact_id=42,
                call_state="reached",
                seconds_talk=9,
            )

    @pytest.mark.asyncio
    async def test_stores_not_reached_for_noanswer(self) -> None:
        store = AsyncMock()
        app = _make_app(result_store=store)
        payload = {
            **VALID_PAYLOAD,
            "call": {**VALID_PAYLOAD["call"], "state": "NOANSWER"},
        }
        async with TestClient(TestServer(app)) as client:
            resp = await client.post(
                "/webhook/unitalk",
                json=payload,
                headers={"X-Webhook-Secret": SECRET},
            )
            assert resp.status == 200
            store.store_result.assert_awaited_once()
            call_args = store.store_result.call_args
            assert call_args.kwargs["call_state"] == "not_reached"

    @pytest.mark.asyncio
    async def test_triggers_bg_update(self) -> None:
        bg_factory = MagicMock()
        bg_manager = AsyncMock()
        bg_factory.bg.return_value = bg_manager
        app = _make_app(bg_factory=bg_factory)
        async with TestClient(TestServer(app)) as client:
            await client.post(
                "/webhook/unitalk",
                json=VALID_PAYLOAD,
                headers={"X-Webhook-Secret": SECRET},
            )
            bg_factory.bg.assert_called_once()
            bg_manager.update.assert_awaited_once_with({})

    @pytest.mark.asyncio
    async def test_ignores_non_call_end_event(self) -> None:
        store = AsyncMock()
        payload = {**VALID_PAYLOAD, "event": "OTHER_EVENT"}
        app = _make_app(result_store=store)
        async with TestClient(TestServer(app)) as client:
            resp = await client.post(
                "/webhook/unitalk",
                json=payload,
                headers={"X-Webhook-Secret": SECRET},
            )
            assert resp.status == 200
            store.store_result.assert_not_awaited()

    @pytest.mark.asyncio
    async def test_returns_400_for_malformed_json(self) -> None:
        app = _make_app()
        async with TestClient(TestServer(app)) as client:
            resp = await client.post(
                "/webhook/unitalk",
                data=b"not json",
                headers={
                    "X-Webhook-Secret": SECRET,
                    "Content-Type": "application/json",
                },
            )
            assert resp.status == 400

    @pytest.mark.asyncio
    async def test_returns_200_for_invalid_meta_format(self) -> None:
        store = AsyncMock()
        payload = {
            **VALID_PAYLOAD,
            "call": {**VALID_PAYLOAD["call"], "meta": "no_colon"},
        }
        app = _make_app(result_store=store)
        async with TestClient(TestServer(app)) as client:
            resp = await client.post(
                "/webhook/unitalk",
                json=payload,
                headers={"X-Webhook-Secret": SECRET},
            )
            assert resp.status == 200
            store.store_result.assert_not_awaited()

    @pytest.mark.asyncio
    async def test_stores_result_even_if_bg_update_fails(self) -> None:
        store = AsyncMock()
        bg_factory = MagicMock()
        bg_factory.bg.side_effect = RuntimeError("no dialog")
        app = _make_app(result_store=store, bg_factory=bg_factory)
        async with TestClient(TestServer(app)) as client:
            resp = await client.post(
                "/webhook/unitalk",
                json=VALID_PAYLOAD,
                headers={"X-Webhook-Secret": SECRET},
            )
            assert resp.status == 200
            store.store_result.assert_awaited_once()
```

**Step 2: Run test to verify it fails**

Run: `pytest tests/webhook/test_unitalk_handler.py -v`
Expected: FAIL — module not found

**Step 3: Write implementation**

Create `call_bot/webhook/unitalk.py`:

```python
"""Unitalk CALL_END webhook handler."""

import structlog
from aiohttp import web
from pydantic import ValidationError

from call_bot.webhook.models import CallEndPayload

logger = structlog.get_logger(__name__)

_ANSWER_STATE = "ANSWER"


def _map_call_state(unitalk_state: str) -> str:
    """Map Unitalk call state to internal call_state."""
    return "reached" if unitalk_state == _ANSWER_STATE else "not_reached"


async def handle_call_end(request: web.Request) -> web.Response:
    """Handle Unitalk CALL_END webhook."""
    # 1. Verify secret
    secret = request.headers.get("X-Webhook-Secret", "")
    if secret != request.app["webhook_secret"]:
        return web.Response(status=403)

    # 2. Parse JSON
    try:
        raw = await request.json()
    except Exception:
        return web.Response(status=400)

    # 3. Ignore non-CALL_END events
    if raw.get("event") != "CALL_END":
        return web.Response(status=200)

    # 4. Validate payload
    try:
        payload = CallEndPayload.model_validate(raw)
    except ValidationError:
        logger.warning("invalid_webhook_payload")
        return web.Response(status=400)

    # 5. Parse composite meta: "contact_id:telegram_id"
    parts = payload.call.meta.split(":", 1)
    if len(parts) != 2:
        logger.warning("invalid_meta_format", meta=payload.call.meta)
        return web.Response(status=200)

    try:
        contact_id = int(parts[0])
        telegram_id = int(parts[1])
    except ValueError:
        logger.warning("invalid_meta_ids", meta=payload.call.meta)
        return web.Response(status=200)

    # 6. Map state and store result
    call_state = _map_call_state(payload.call.state)
    await request.app["result_store"].store_result(
        telegram_id=telegram_id,
        contact_id=contact_id,
        call_state=call_state,
        seconds_talk=payload.call.seconds_talk,
    )

    logger.info(
        "webhook_result_stored",
        contact_id=contact_id,
        call_state=call_state,
    )

    # 7. Trigger dialog redraw (best-effort)
    try:
        bg_factory = request.app["bg_factory"]
        bot = request.app["bot"]
        bg = bg_factory.bg(bot=bot, user_id=telegram_id, chat_id=telegram_id)
        await bg.update({})
    except Exception:
        logger.exception("bg_update_failed", telegram_id=telegram_id)

    return web.Response(status=200)


def create_unitalk_routes(app: web.Application) -> None:
    """Register Unitalk webhook routes on aiohttp app."""
    app.router.add_post("/webhook/unitalk", handle_call_end)
```

**Step 4: Run tests**

Run: `pytest tests/webhook/test_unitalk_handler.py -v`
Expected: all PASS

**Step 5: Commit**

```bash
git add call_bot/webhook/unitalk.py tests/webhook/test_unitalk_handler.py
git commit -m "feat: add Unitalk CALL_END webhook handler"
```

---

### Task 5: Webhook server — aiohttp app factory + runner

**Files:**
- Create: `call_bot/webhook/server.py`
- Test: `tests/webhook/test_server.py`

**Step 1: Write the failing test**

Create `tests/webhook/test_server.py`:

```python
"""Tests for webhook aiohttp server factory."""

from unittest.mock import AsyncMock, MagicMock

import pytest
from aiohttp.test_utils import TestClient, TestServer

from call_bot.webhook.server import create_webhook_app


class TestCreateWebhookApp:
    @pytest.mark.asyncio
    async def test_app_has_webhook_route(self) -> None:
        app = create_webhook_app(
            webhook_secret="secret",
            bot=MagicMock(),
            bg_factory=MagicMock(),
            result_store=AsyncMock(),
        )
        async with TestClient(TestServer(app)) as client:
            resp = await client.post(
                "/webhook/unitalk",
                json={"event": "OTHER"},
                headers={"X-Webhook-Secret": "secret"},
            )
            assert resp.status == 200

    @pytest.mark.asyncio
    async def test_health_endpoint(self) -> None:
        app = create_webhook_app(
            webhook_secret="secret",
            bot=MagicMock(),
            bg_factory=MagicMock(),
            result_store=AsyncMock(),
        )
        async with TestClient(TestServer(app)) as client:
            resp = await client.get("/health")
            assert resp.status == 200
```

**Step 2: Run test to verify it fails**

Run: `pytest tests/webhook/test_server.py -v`
Expected: FAIL — module not found

**Step 3: Write implementation**

Create `call_bot/webhook/server.py`:

```python
"""Webhook aiohttp server — factory and runner."""

import structlog
from aiohttp import web

from call_bot.webhook.unitalk import create_unitalk_routes

logger = structlog.get_logger(__name__)


async def _health(_request: web.Request) -> web.Response:
    return web.Response(text="ok")


def create_webhook_app(
    *,
    webhook_secret: str,
    bot: object,
    bg_factory: object,
    result_store: object,
) -> web.Application:
    """Create aiohttp app for webhook endpoints."""
    app = web.Application()
    app["webhook_secret"] = webhook_secret
    app["bot"] = bot
    app["bg_factory"] = bg_factory
    app["result_store"] = result_store
    app.router.add_get("/health", _health)
    create_unitalk_routes(app)
    return app


async def run_webhook_server(
    app: web.Application,
    *,
    host: str = "0.0.0.0",
    port: int = 8080,
) -> None:
    """Start aiohttp server (non-blocking, for use with asyncio)."""
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, host, port)
    logger.info("webhook_server_starting", host=host, port=port)
    await site.start()
```

**Step 4: Run tests**

Run: `pytest tests/webhook/test_server.py -v`
Expected: all PASS

**Step 5: Commit**

```bash
git add call_bot/webhook/server.py tests/webhook/test_server.py
git commit -m "feat: add aiohttp webhook server factory"
```

---

### Task 6: WebhookProvider — Dishka DI provider

**Files:**
- Create: `call_bot/providers/webhook.py`
- Test: `tests/providers/test_providers.py` (verify resolution)

**Step 1: Write the provider**

Create `call_bot/providers/webhook.py`:

```python
"""Webhook DI provider — Redis client + WebhookResultStore."""

from collections.abc import AsyncIterable

from dishka import Provider, Scope, provide
from redis.asyncio import Redis

from call_bot.config import Settings
from call_bot.services.webhook_result_store import WebhookResultStore


class WebhookProvider(Provider):
    """APP scope: Redis client and WebhookResultStore."""

    @provide(scope=Scope.APP)
    async def redis_client(self, settings: Settings) -> AsyncIterable[Redis]:
        """Redis client for webhook result storage."""
        client: Redis = Redis.from_url(settings.redis_url, decode_responses=True)
        yield client
        await client.aclose()

    @provide(scope=Scope.APP)
    def result_store(self, redis: Redis) -> WebhookResultStore:
        """WebhookResultStore backed by Redis."""
        return WebhookResultStore(redis)
```

**Step 2: Verify auto-discovery picks it up**

Run: `python -c "from call_bot.providers import get_all_providers; print([type(p).__name__ for p in get_all_providers()])"`
Expected: output includes `WebhookProvider`

**Step 3: Commit**

```bash
git add call_bot/providers/webhook.py
git commit -m "feat: add WebhookProvider for DI"
```

---

### Task 7: Meta format — composite meta in on_call

**Files:**
- Modify: `call_bot/features/manager/dialog/windows/contact_card.py`
- Test: `tests/features/test_contact_card.py`

**Step 1: Update existing test for meta format**

In `tests/features/test_contact_card.py`, find `TestOnCallImpl` and update the success test to pass `telegram_id` and verify composite meta:

```python
@pytest.mark.asyncio
async def test_success(self) -> None:
    initiator = AsyncMock(spec=CallInitiator)
    error = await on_call_impl(
        sip_line="10001",
        phone="+998901234567",
        contact_id=42,
        telegram_id=111222,
        call_initiator=initiator,
    )
    assert error is None
    initiator.direct_call.assert_called_once_with(
        sip="10001",
        number="+998901234567",
        meta="42:111222",
    )
```

Update all other `on_call_impl` test calls to include `telegram_id=111222`.

**Step 2: Run test to verify it fails**

Run: `pytest tests/features/test_contact_card.py::TestOnCallImpl -v`
Expected: FAIL — `telegram_id` unexpected argument

**Step 3: Update on_call_impl signature**

In `call_bot/features/manager/dialog/windows/contact_card.py`, update `on_call_impl`:

```python
async def on_call_impl(
    *,
    sip_line: str | None,
    phone: str,
    contact_id: int,
    telegram_id: int,
    call_initiator: CallInitiator,
) -> str | None:
    if sip_line is None:
        return ManagerTemplates.call_error_no_sip()

    try:
        await call_initiator.direct_call(
            sip=sip_line,
            number=phone,
            meta=f"{contact_id}:{telegram_id}",
        )
    except SipNotFoundError:
        return ManagerTemplates.call_error_no_sip()
    except SipNotReadyError:
        return ManagerTemplates.call_error_sip_busy()
    except WrongPhoneError:
        return ManagerTemplates.call_error_wrong_phone()
    except UnitalkError as exc:
        logger.warning("unitalk_call_failed", contact_id=contact_id, error=str(exc))
        return ManagerTemplates.call_error_generic()

    return None
```

**Step 4: Update on_call wrapper to pass telegram_id**

```python
@inject
async def on_call(
    callback: CallbackQuery,
    _widget: Button,
    dialog_manager: DialogManager,
    call_initiator: FromDishka[CallInitiator],
) -> None:
    contact_id: int = dialog_manager.dialog_data["contact_id"]
    phone: str = dialog_manager.dialog_data["phone"]
    sip_line: str | None = dialog_manager.dialog_data.get("sip_line")

    error = await on_call_impl(
        sip_line=sip_line,
        phone=phone,
        contact_id=contact_id,
        telegram_id=callback.from_user.id,
        call_initiator=call_initiator,
    )
    if error is not None:
        await callback.answer(error, show_alert=True)
    else:
        await callback.answer(ManagerTemplates.call_initiated())
```

**Step 5: Run tests**

Run: `pytest tests/features/test_contact_card.py -v`
Expected: all PASS

**Step 6: Commit**

```bash
git add call_bot/features/manager/dialog/windows/contact_card.py tests/features/test_contact_card.py
git commit -m "feat: send composite meta (contact_id:telegram_id) in direct_call"
```

---

### Task 8: Templates — call result display

**Files:**
- Modify: `call_bot/features/manager/templates.py`
- Test: `tests/features/manager/test_templates.py`

**Step 1: Add test for new templates**

In `tests/features/manager/test_templates.py`, add:

```python
class TestCallResultTemplates:
    def test_call_result_reached_with_seconds(self) -> None:
        text = ManagerTemplates.call_result_reached(seconds_talk=9)
        assert "9" in text

    def test_call_result_reached_zero_seconds(self) -> None:
        text = ManagerTemplates.call_result_reached(seconds_talk=0)
        assert text  # non-empty

    def test_call_result_not_reached(self) -> None:
        text = ManagerTemplates.call_result_not_reached()
        assert text  # non-empty

    def test_call_result_text_reached(self) -> None:
        text = ManagerTemplates.call_result_text(
            call_state="reached", seconds_talk=9
        )
        assert "9" in text

    def test_call_result_text_not_reached(self) -> None:
        text = ManagerTemplates.call_result_text(
            call_state="not_reached", seconds_talk=0
        )
        assert text
```

**Step 2: Run test to verify it fails**

Run: `pytest tests/features/manager/test_templates.py::TestCallResultTemplates -v`
Expected: FAIL — method not found

**Step 3: Add template methods**

In `call_bot/features/manager/templates.py`, add after `call_error_generic()`:

```python
    @staticmethod
    def call_result_reached(*, seconds_talk: int) -> str:
        return _t(
            ru=f"✅ Дозвонилась ({seconds_talk} сек)",
            uz=f"✅ Javob berdi ({seconds_talk} sek)",
        )

    @staticmethod
    def call_result_not_reached() -> str:
        return _t(
            ru="❌ Не дозвонилась",
            uz="❌ Javob bermadi",
        )

    @staticmethod
    def call_result_text(*, call_state: str, seconds_talk: int) -> str:
        """Format call result for display on contact card."""
        if call_state == "reached":
            return ManagerTemplates.call_result_reached(seconds_talk=seconds_talk)
        return ManagerTemplates.call_result_not_reached()
```

**Step 4: Run tests**

Run: `pytest tests/features/manager/test_templates.py -v`
Expected: all PASS

**Step 5: Commit**

```bash
git add call_bot/features/manager/templates.py tests/features/manager/test_templates.py
git commit -m "feat: add call result display templates"
```

---

### Task 9: Getter updates — merge webhook results

**Files:**
- Modify: `call_bot/features/manager/dialog/windows/batch_list.py`
- Modify: `call_bot/features/manager/dialog/windows/contact_card.py`
- Test: `tests/features/test_batch_list.py`
- Test: `tests/features/test_contact_card.py`

**Step 1: Write failing test for batch_list getter merge**

In `tests/features/test_batch_list.py`, add a new test class:

```python
from call_bot.services.webhook_result_store import CallResult


class TestBatchListWebhookMerge:
    @pytest.mark.asyncio
    async def test_merges_webhook_results(self) -> None:
        batch = [
            {"contact_id": 1, "call_state": None},
            {"contact_id": 2, "call_state": None},
        ]
        dialog_data: dict[str, Any] = {
            "batch": batch,
            "last_contact_id": 2,
            "sip_line": "10001",
        }
        result_store = AsyncMock()
        result_store.consume_results.return_value = {
            1: CallResult(call_state="reached", seconds_talk=9),
        }
        batch_service = AsyncMock()
        manager_reader = AsyncMock()

        result = await batch_list_getter_impl(
            batch_service=batch_service,
            manager_reader=manager_reader,
            manager=_make_manager(1),
            dialog_data=dialog_data,
            result_store=result_store,
            telegram_id=111,
        )

        assert batch[0]["call_state"] == "reached"
        assert batch[0]["seconds_talk"] == 9
        assert batch[1]["call_state"] is None
        result_store.consume_results.assert_awaited_once_with(111)

    @pytest.mark.asyncio
    async def test_no_webhook_results_is_noop(self) -> None:
        batch = [{"contact_id": 1, "call_state": None}]
        dialog_data: dict[str, Any] = {
            "batch": batch,
            "last_contact_id": 1,
            "sip_line": "10001",
        }
        result_store = AsyncMock()
        result_store.consume_results.return_value = {}
        batch_service = AsyncMock()
        manager_reader = AsyncMock()

        await batch_list_getter_impl(
            batch_service=batch_service,
            manager_reader=manager_reader,
            manager=_make_manager(1),
            dialog_data=dialog_data,
            result_store=result_store,
            telegram_id=111,
        )

        assert batch[0]["call_state"] is None
```

**Step 2: Run test to verify it fails**

Run: `pytest tests/features/test_batch_list.py::TestBatchListWebhookMerge -v`
Expected: FAIL — `result_store` unexpected argument

**Step 3: Update batch_list_getter_impl**

In `call_bot/features/manager/dialog/windows/batch_list.py`:

Add imports:
```python
from call_bot.services.webhook_result_store import WebhookResultStore
```

Update `batch_list_getter_impl` signature — add `result_store` and `telegram_id` params. After the batch is loaded (either from FSM or fresh), add merge logic before the rendering section:

```python
async def batch_list_getter_impl(
    *,
    batch_service: BatchService,
    manager_reader: ManagerReader,
    manager: Manager | None,
    dialog_data: dict[str, Any],
    result_store: WebhookResultStore,
    telegram_id: int,
) -> dict[str, object]:
    batch: list[dict[str, Any]] | None = dialog_data.get("batch")

    if batch is None:
        # ... existing first-load logic (unchanged) ...
        pass

    # Merge pending webhook results
    if batch is not None:
        results = await result_store.consume_results(telegram_id)
        for entry in batch:
            cid = entry["contact_id"]
            if cid in results:
                entry["call_state"] = results[cid].call_state
                entry["seconds_talk"] = results[cid].seconds_talk

    # ... existing rendering logic (unchanged) ...
```

Update `batch_list_getter` wrapper to inject `WebhookResultStore` and pass `telegram_id`:

```python
@inject
async def batch_list_getter(
    batch_service: FromDishka[BatchService],
    manager_reader: FromDishka[ManagerReader],
    result_store: FromDishka[WebhookResultStore],
    dialog_manager: DialogManager,
    **_kwargs: object,
) -> dict[str, object]:
    manager: Manager | None = dialog_manager.middleware_data.get("manager")
    return await batch_list_getter_impl(
        batch_service=batch_service,
        manager_reader=manager_reader,
        manager=manager,
        dialog_data=dialog_manager.dialog_data,
        result_store=result_store,
        telegram_id=dialog_manager.event.from_user.id,
    )
```

**Step 4: Update existing batch_list tests to pass result_store and telegram_id**

All existing `batch_list_getter_impl` calls in tests need `result_store=AsyncMock()` (with `consume_results.return_value = {}`) and `telegram_id=111`.

**Step 5: Run batch_list tests**

Run: `pytest tests/features/test_batch_list.py -v`
Expected: all PASS

**Step 6: Write failing test for contact_card getter merge**

In `tests/features/test_contact_card.py`, add:

```python
from call_bot.services.webhook_result_store import CallResult


class TestContactCardWebhookMerge:
    @pytest.mark.asyncio
    async def test_shows_result_when_reached(self) -> None:
        batch = [
            {"contact_id": 42, "call_state": "reached", "seconds_talk": 9},
        ]
        reader = AsyncMock(spec=ContactReader)
        reader.get_by_id.return_value = _make_contact(42, "+998901234567")
        result_store = AsyncMock()
        result_store.consume_results.return_value = {}

        result = await contact_card_getter_impl(
            contact_id=42,
            reader=reader,
            batch=batch,
            result_store=result_store,
            telegram_id=111,
        )

        assert result["has_result"] is True
        assert result["no_result"] is False
        assert "result_text" in result

    @pytest.mark.asyncio
    async def test_shows_buttons_when_no_result(self) -> None:
        batch = [{"contact_id": 42, "call_state": None}]
        reader = AsyncMock(spec=ContactReader)
        reader.get_by_id.return_value = _make_contact(42, "+998901234567")
        result_store = AsyncMock()
        result_store.consume_results.return_value = {}

        result = await contact_card_getter_impl(
            contact_id=42,
            reader=reader,
            batch=batch,
            result_store=result_store,
            telegram_id=111,
        )

        assert result["has_result"] is False
        assert result["no_result"] is True
        assert "result_text" not in result

    @pytest.mark.asyncio
    async def test_merges_webhook_result(self) -> None:
        batch = [{"contact_id": 42, "call_state": None}]
        reader = AsyncMock(spec=ContactReader)
        reader.get_by_id.return_value = _make_contact(42, "+998901234567")
        result_store = AsyncMock()
        result_store.consume_results.return_value = {
            42: CallResult(call_state="reached", seconds_talk=15),
        }

        result = await contact_card_getter_impl(
            contact_id=42,
            reader=reader,
            batch=batch,
            result_store=result_store,
            telegram_id=111,
        )

        assert result["has_result"] is True
        assert batch[0]["call_state"] == "reached"
```

**Step 7: Update contact_card_getter_impl**

In `call_bot/features/manager/dialog/windows/contact_card.py`:

Add imports:
```python
from call_bot.services.webhook_result_store import WebhookResultStore
```

Update `contact_card_getter_impl`:

```python
async def contact_card_getter_impl(
    *,
    contact_id: int,
    reader: ContactReader,
    batch: list[dict[str, Any]],
    result_store: WebhookResultStore,
    telegram_id: int,
) -> dict[str, object]:
    contact = await reader.get_by_id(contact_id)

    # Merge pending webhook results
    results = await result_store.consume_results(telegram_id)
    for entry in batch:
        cid = entry["contact_id"]
        if cid in results:
            entry["call_state"] = results[cid].call_state
            entry["seconds_talk"] = results[cid].seconds_talk

    # Find this contact's state
    call_state: str | None = None
    seconds_talk: int = 0
    for entry in batch:
        if entry["contact_id"] == contact_id:
            call_state = entry.get("call_state")
            seconds_talk = entry.get("seconds_talk", 0)
            break

    card_text = ManagerTemplates.contact_card(
        phone=contact.phone,
        name=contact.name,
        city=contact.city,
        age=contact.age,
        height=contact.height,
        weight=contact.weight,
        children_count=contact.children_count,
        cesarean_count=contact.cesarean_count,
        blood_type=contact.blood_type,
    )

    result: dict[str, object] = {
        "contact_id": contact.id,
        "phone": contact.phone,
        "name": contact.name or contact.phone,
        "card_text": card_text,
        "has_result": call_state is not None,
        "no_result": call_state is None,
    }
    if call_state is not None:
        result["result_text"] = ManagerTemplates.call_result_text(
            call_state=call_state,
            seconds_talk=seconds_talk,
        )
    return result
```

Update `contact_card_getter` wrapper:

```python
@inject
async def contact_card_getter(
    dialog_manager: DialogManager,
    reader: FromDishka[ContactReader],
    result_store: FromDishka[WebhookResultStore],
    **_kwargs: object,
) -> dict[str, object]:
    contact_id: int = dialog_manager.dialog_data["contact_id"]
    batch: list[dict[str, Any]] = dialog_manager.dialog_data["batch"]
    result = await contact_card_getter_impl(
        contact_id=contact_id,
        reader=reader,
        batch=batch,
        result_store=result_store,
        telegram_id=dialog_manager.event.from_user.id,
    )
    dialog_manager.dialog_data["phone"] = result["phone"]
    return result
```

**Step 8: Update existing contact_card tests**

All existing `contact_card_getter_impl` calls need `batch`, `result_store`, `telegram_id` params.

**Step 9: Run all tests**

Run: `pytest tests/features/test_contact_card.py tests/features/test_batch_list.py -v`
Expected: all PASS

**Step 10: Commit**

```bash
git add call_bot/features/manager/dialog/windows/batch_list.py call_bot/features/manager/dialog/windows/contact_card.py tests/features/test_batch_list.py tests/features/test_contact_card.py
git commit -m "feat: merge webhook results in dialog getters"
```

---

### Task 10: Dialog window — conditional widget visibility

**Files:**
- Modify: `call_bot/features/manager/dialog/__init__.py`
- Modify: `call_bot/features/manager/dialog/windows/contact_card.py`

**Step 1: Add `when` param to widgets in contact_card.py**

In `contact_card.py`, update widget definitions:

```python
CALL_BUTTON = Button(
    text=Const(ManagerTemplates.btn_call()),
    id="call",
    on_click=on_call,
    when="no_result",
)

REACHED_BUTTON = Button(
    text=Const(ManagerTemplates.btn_reached()),
    id="reached",
    on_click=on_reached,
    when="no_result",
)

NOT_REACHED_BUTTON = Button(
    text=Const(ManagerTemplates.btn_not_reached()),
    id="not_reached",
    on_click=on_not_reached,
    when="no_result",
)
```

**Step 2: Add result_text Format to dialog window**

In `call_bot/features/manager/dialog/__init__.py`, update the contact_card Window:

```python
Window(
    Format("{card_text}"),
    Format("\n{result_text}", when="has_result"),
    CALL_BUTTON,
    REACHED_BUTTON,
    NOT_REACHED_BUTTON,
    BACK_BUTTON,
    getter=contact_card_getter,
    state=ManagerSG.contact_card,
),
```

**Step 3: Verify manually**

Run: `python -c "from call_bot.features.manager.dialog import create_dialog; d = create_dialog(); print('OK')"`
Expected: `OK` (no import errors)

**Step 4: Commit**

```bash
git add call_bot/features/manager/dialog/__init__.py call_bot/features/manager/dialog/windows/contact_card.py
git commit -m "feat: conditional button visibility based on call result"
```

---

### Task 11: main.py — wire webhook server + polling

**Files:**
- Modify: `main.py`

**Step 1: Move setup_dialogs out of create_dp**

In `main.py`, `create_dp()` currently calls `setup_dialogs(dp)`. Remove it and return just the Dispatcher. Call `setup_dialogs()` in `main()` instead.

Updated `create_dp`:
```python
def create_dp(storage: BaseStorage | None = None) -> Dispatcher:
    """Build Dispatcher with middleware and routers (no dialog setup)."""
    if storage is None:
        storage = RedisStorage.from_url(get_settings().redis_url)
    dp = Dispatcher(
        storage=storage,
        fsm_strategy=FSMStrategy.USER_IN_TOPIC,
    )
    for mw in get_global_middleware():
        dp.update.outer_middleware(mw)
    for router in auto_discover():
        dp.include_router(router)
    return dp
```

Updated `main()`:
```python
async def main() -> None:
    """Initialize and start the bot with webhook server."""
    settings = get_settings()
    setup_logging(json_logs=not settings.debug)
    logger.info("bot_starting")

    dp = create_dp()
    bg_factory = setup_dialogs(dp)

    container = make_async_container(*get_all_providers())
    setup_dishka(container=container, router=dp, auto_inject=True)
    dp.shutdown.register(container.close)

    bot = Bot(
        token=settings.bot_token,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )

    # Get WebhookResultStore from DI container (composition root — OK per DI rules)
    result_store = await container.get(WebhookResultStore)

    # Create webhook server
    webhook_app = create_webhook_app(
        webhook_secret=settings.unitalk_webhook_secret,
        bot=bot,
        bg_factory=bg_factory,
        result_store=result_store,
    )

    async def _on_startup() -> None:
        await provide_menu(bot)
        await _setup_bot_info(bot)

    dp.startup.register(_on_startup)

    # Start webhook server (non-blocking), then run polling (blocking)
    await run_webhook_server(webhook_app, port=settings.webhook_port)
    logger.info("webhook_server_started", port=settings.webhook_port)

    try:
        await dp.start_polling(bot)
    finally:
        logger.info("bot_stopping")
```

Add imports:
```python
from call_bot.services.webhook_result_store import WebhookResultStore
from call_bot.webhook.server import create_webhook_app, run_webhook_server
```

**Step 2: Update tests that use create_dp**

Any test importing `create_dp` needs to call `setup_dialogs(dp)` after. Check test files:
- `tests/features/test_start.py` — already calls `setup_dialogs(dp)` separately
- Other test files — search for `create_dp` usage and add `setup_dialogs(dp)` if needed

**Step 3: Verify bot starts**

Run: `python -c "import asyncio; from main import create_dp; dp = create_dp(); print('OK')"`
Expected: `OK`

**Step 4: Commit**

```bash
git add main.py
git commit -m "feat: wire webhook server alongside polling in main.py"
```

---

### Task 12: Update rules — architecture.md

**Files:**
- Modify: `.claude/rules/architecture.md`
- Modify: `.claude/rules/handlers.md`
- Modify: `.claude/rules/security.md`

**Step 1: Update architecture.md**

Add webhook package to project structure:
```
  webhook/
    __init__.py                    # empty
    server.py                      # create_webhook_app() + run_webhook_server()
    unitalk.py                     # handle_call_end() — Unitalk CALL_END handler
    models.py                      # CallEndPayload, CallData (Pydantic)
```

Add `webhook_result_store.py` under `services/`.
Add `webhook.py` under `providers/`.

**Step 2: Update handlers.md**

Add rule about webhook handler pattern:
```
26. **Webhook handler** — aiohttp `web.Request` → verify secret → parse payload → store result in Redis → trigger BgManager.update() → return 200. Webhook results stored separately from FSM (Redis hash), merged by dialog getters
27. **BgManagerFactory** — `setup_dialogs(dp)` returns it. Store at startup, pass to webhook server. `bg.update({})` triggers dialog window redraw from background
```

**Step 3: Update security.md**

Confirm rule #7 covers webhook verification. No changes needed if already there.

**Step 4: Commit**

```bash
git add .claude/rules/architecture.md .claude/rules/handlers.md
git commit -m "docs: update rules for webhook architecture"
```

---

### Task 13: Run full quality cycle

**Step 1:** `/lint` — ruff + mypy + PyCharm diagnostics, fix all issues
**Step 2:** `/test` — run all tests, fix failures
**Step 3:** `/test-quality` — hypothesis + mutmut
**Step 4:** `/audit` — complexity, dead code, security, typing
**Step 5:** `/commit` — final commit
**Step 6:** `/progress` — update PROGRESS.md
