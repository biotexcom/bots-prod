# Phase 27 — Автоматизация результатов звонков: Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Убрать ручные кнопки reached/not_reached. Webhook CALL_END автоматически определяет результат по `unitalk_state`. Добавить "Перезвонить" для BUSY/NO_ANSWER/CANCEL. Polling fallback для потерянных webhook.

**Architecture:** Единый статус `unitalk_state` вместо `call_state`. Webhook записывает `unitalk_state` в Redis, getter забирает и сохраняет в `BatchEntry`. Polling task (asyncio) — страховка: каждые 30с проверяет Redis и pull API. `time.time()` вместо `time.monotonic()`.

**Tech Stack:** Python 3.13, aiogram-dialog, structlog, Redis, httpx, Dishka DI, pytest-asyncio

---

### Task 1: Обновить `CallResult` и `WebhookResultStore` — добавить `unitalk_state`

**Files:**
- Modify: `call_bot/services/webhook_result_store.py`
- Modify: `call_bot/services/protocols.py`
- Test: `tests/services/test_webhook_result_store.py` (новый)

**Step 1: Write failing tests**

```python
# tests/services/test_webhook_result_store.py
"""Tests for CallResult and WebhookResultStore with unitalk_state."""
import pytest
from call_bot.services.webhook_result_store import CallResult

class TestCallResult:
    def test_has_unitalk_state_field(self) -> None:
        r = CallResult(unitalk_state="ANSWER", seconds_talk=15)
        assert r.unitalk_state == "ANSWER"
        assert r.seconds_talk == 15

    def test_no_call_state_field(self) -> None:
        """call_state removed — only unitalk_state."""
        r = CallResult(unitalk_state="BUSY", seconds_talk=0)
        assert not hasattr(r, "call_state")
```

**Step 2: Run tests to verify they fail**

Run: `pytest tests/services/test_webhook_result_store.py -v`
Expected: FAIL — `CallResult` still has `call_state`, not `unitalk_state`

**Step 3: Update `CallResult` and `WebhookResultStore`**

`call_bot/services/webhook_result_store.py`:
```python
@dataclass(frozen=True, slots=True)
class CallResult:
    """Call result from Unitalk webhook."""
    unitalk_state: str  # raw Unitalk state: ANSWER, BUSY, NO_ANSWER, CANCEL, etc.
    seconds_talk: int
```

Update `store_result()` signature — add `unitalk_state` param, store it in Redis JSON:
```python
async def store_result(
    self,
    telegram_id: int,
    contact_id: int,
    unitalk_state: str,
    seconds_talk: int,
) -> None:
    key = f"{_KEY_PREFIX}:{telegram_id}"
    value = json.dumps({"unitalk_state": unitalk_state, "seconds_talk": seconds_talk})
    async with self._redis.pipeline(transaction=False) as pipe:
        pipe.hset(key, str(contact_id), value)
        pipe.expire(key, _TTL_SECONDS)
        await pipe.execute()
    logger.info(
        "result_stored",
        telegram_id=telegram_id,
        contact_id=contact_id,
        unitalk_state=unitalk_state,
    )
```

Add `peek_results()` — read WITHOUT delete (for polling fallback):
```python
async def peek_results(self, telegram_id: int) -> dict[int, CallResult]:
    """Check if results exist WITHOUT deleting them. Used by polling fallback."""
    key = f"{_KEY_PREFIX}:{telegram_id}"
    raw: dict[Any, Any] = await self._redis.hgetall(key)  # type: ignore[misc]
    if not raw:
        return {}
    return {int(k): CallResult(**json.loads(v)) for k, v in raw.items()}
```

Update `consume_results()` — deserialize `unitalk_state`:
```python
return {int(k): CallResult(**json.loads(v)) for k, v in raw.items()}
```
(This already works since we changed the JSON keys.)

**Step 4: Update protocols**

`call_bot/services/protocols.py`:
```python
@runtime_checkable
class WebhookResultWriter(Protocol):
    """Webhook handler — store call result."""
    async def store_result(
        self,
        telegram_id: int,
        contact_id: int,
        unitalk_state: str,
        seconds_talk: int,
    ) -> None: ...

@runtime_checkable
class WebhookResultPeeker(Protocol):
    """Polling fallback — peek at results without consuming."""
    async def peek_results(self, telegram_id: int) -> dict[int, CallResult]: ...
```

**Step 5: Update DI provider**

`call_bot/providers/webhook.py` — add `WebhookResultPeeker` to `AnyOf`:
```python
def result_store(
    self, redis: Redis,
) -> AnyOf[WebhookResultStore, WebhookResultWriter, WebhookResultConsumer, WebhookResultPeeker]:
    return WebhookResultStore(redis)
```

**Step 6: Run tests**

Run: `pytest tests/services/test_webhook_result_store.py -v`
Expected: PASS

**Step 7: Commit**

```bash
git add call_bot/services/webhook_result_store.py call_bot/services/protocols.py call_bot/providers/webhook.py tests/services/test_webhook_result_store.py
git commit -m "feat(phase27): replace call_state with unitalk_state in CallResult, add peek_results"
```

---

### Task 2: Обновить `BatchEntry` — `unitalk_state` + `retry_count`

**Files:**
- Modify: `call_bot/features/trainee/types.py`

**Step 1: Update `BatchEntry`**

```python
# call_bot/features/trainee/types.py
"""Typed structures for trainee feature FSM data."""
from typing import NotRequired, TypedDict

class BatchEntry(TypedDict):
    contact_id: int
    unitalk_state: str | None  # raw Unitalk state (was call_state)
    seconds_talk: NotRequired[int]
    call_initiated_at: NotRequired[float]  # time.time() timestamp
    retry_count: NotRequired[int]  # default 0, max 2
```

**Step 2: Commit**

```bash
git add call_bot/features/trainee/types.py
git commit -m "feat(phase27): rename call_state to unitalk_state in BatchEntry, add retry_count"
```

---

### Task 3: Обновить `webhook/unitalk.py` — передавать `unitalk_state`

**Files:**
- Modify: `call_bot/webhook/unitalk.py`
- Modify: `tests/webhook/test_unitalk_handler.py`

**Step 1: Write/update failing tests**

Replace `test_stores_reached_result` and `test_stores_not_reached_for_noanswer`:
```python
@pytest.mark.asyncio
async def test_stores_result_with_unitalk_state(self) -> None:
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
            unitalk_state="ANSWER",
            seconds_talk=9,
        )

@pytest.mark.asyncio
async def test_stores_busy_unitalk_state(self) -> None:
    store = AsyncMock()
    app = _make_app(result_store=store)
    payload = {**VALID_PAYLOAD, "call": {**VALID_PAYLOAD["call"], "state": "BUSY"}}
    async with TestClient(TestServer(app)) as client:
        resp = await client.post(
            "/webhook/unitalk", json=payload,
            headers={"X-Webhook-Secret": SECRET},
        )
        assert resp.status == 200
        assert store.store_result.call_args.kwargs["unitalk_state"] == "BUSY"

@pytest.mark.asyncio
async def test_stores_no_answer_unitalk_state(self) -> None:
    store = AsyncMock()
    app = _make_app(result_store=store)
    payload = {**VALID_PAYLOAD, "call": {**VALID_PAYLOAD["call"], "state": "NO_ANSWER"}}
    async with TestClient(TestServer(app)) as client:
        resp = await client.post(
            "/webhook/unitalk", json=payload,
            headers={"X-Webhook-Secret": SECRET},
        )
        assert resp.status == 200
        assert store.store_result.call_args.kwargs["unitalk_state"] == "NO_ANSWER"
```

**Step 2: Run tests to verify they fail**

Run: `pytest tests/webhook/test_unitalk_handler.py -v`

**Step 3: Update `handle_call_end()`**

Remove `_map_call_state()` function and `_ANSWER_STATE` constant. Pass raw `unitalk_state`:
```python
# Remove these lines:
# _ANSWER_STATE = "ANSWER"
# def _map_call_state(unitalk_state: str) -> str: ...
# call_state = _map_call_state(payload.call.state)

# Replace store_result call:
try:
    await request.app["result_store"].store_result(
        telegram_id=telegram_id,
        contact_id=contact_id,
        unitalk_state=payload.call.state,
        seconds_talk=payload.call.seconds_talk,
    )
except Exception:
    logger.exception(
        "webhook_store_failed",
        telegram_id=telegram_id,
        contact_id=contact_id,
        unitalk_state=payload.call.state,
    )
    return web.Response(status=200)

logger.info(
    "webhook_result_stored",
    contact_id=contact_id,
    unitalk_state=payload.call.state,
)
```

**Step 4: Run tests**

Run: `pytest tests/webhook/test_unitalk_handler.py -v`
Expected: PASS

**Step 5: Commit**

```bash
git add call_bot/webhook/unitalk.py tests/webhook/test_unitalk_handler.py
git commit -m "feat(phase27): pass raw unitalk_state to store_result, remove _map_call_state"
```

---

### Task 4: Обновить шаблоны — новые тексты и иконки

**Files:**
- Modify: `call_bot/features/trainee/templates.py`
- Test: `tests/templates/test_manager_templates.py` (новый)

**Step 1: Write failing tests**

```python
# tests/templates/test_manager_templates.py
"""Tests for ManagerTemplates — Phase 27 unitalk_state texts."""
from call_bot.features.trainee.templates import ManagerTemplates

class TestCallResultTexts:
    def test_result_answer(self) -> None:
        text = ManagerTemplates.call_result_text(unitalk_state="ANSWER", seconds_talk=15)
        assert "15" in text

    def test_result_busy(self) -> None:
        text = ManagerTemplates.call_result_text(unitalk_state="BUSY", seconds_talk=0)
        assert len(text) > 0

    def test_result_no_answer(self) -> None:
        text = ManagerTemplates.call_result_text(unitalk_state="NO_ANSWER", seconds_talk=0)
        assert len(text) > 0

    def test_result_cancel(self) -> None:
        text = ManagerTemplates.call_result_text(unitalk_state="CANCEL", seconds_talk=0)
        assert len(text) > 0

    def test_result_unknown(self) -> None:
        text = ManagerTemplates.call_result_text(unitalk_state="SOMETHING_ELSE", seconds_talk=0)
        assert len(text) > 0

class TestStatusIcon:
    def test_none_is_empty(self) -> None:
        assert ManagerTemplates.status_icon(None) == "\u2b1c"

    def test_answer_is_check(self) -> None:
        assert ManagerTemplates.status_icon("ANSWER") == "\u2705"

    def test_busy_is_check(self) -> None:
        assert ManagerTemplates.status_icon("BUSY") == "\u2705"

    def test_no_answer_is_phone_off(self) -> None:
        assert ManagerTemplates.status_icon("NO_ANSWER") == "\U0001f4f5"

    def test_cancel_is_phone_off(self) -> None:
        assert ManagerTemplates.status_icon("CANCEL") == "\U0001f4f5"

    def test_unknown_is_phone_off(self) -> None:
        assert ManagerTemplates.status_icon("WEIRD_STATE") == "\U0001f4f5"

class TestRetryButton:
    def test_btn_retry_call_exists(self) -> None:
        text = ManagerTemplates.btn_retry_call()
        assert len(text) > 0
```

**Step 2: Run tests to verify they fail**

Run: `pytest tests/templates/test_manager_templates.py -v`

**Step 3: Update templates**

`call_bot/features/trainee/templates.py` — изменения:

**Удалить:** `call_manual_prompt()`, `btn_reached()`, `btn_not_reached()`, `call_result_not_reached()`

**Обновить `status_icon()`** — принимает `unitalk_state` (был `call_state`):
```python
@staticmethod
def status_icon(unitalk_state: str | None) -> str:
    if unitalk_state is None:
        return "\u2b1c"
    if unitalk_state in ("ANSWER", "BUSY"):
        return "\u2705"
    return "\U0001f4f5"
```

**Обновить `call_result_text()`** — маппинг по `unitalk_state`:
```python
@staticmethod
def call_result_text(*, unitalk_state: str, seconds_talk: int) -> str:
    """Format call result for display on contact card."""
    if unitalk_state == "ANSWER":
        return ManagerTemplates.call_result_reached(seconds_talk=seconds_talk)
    if unitalk_state == "BUSY":
        return ManagerTemplates.call_result_busy()
    if unitalk_state == "NO_ANSWER":
        return ManagerTemplates.call_result_no_answer()
    if unitalk_state == "CANCEL":
        return ManagerTemplates.call_result_cancel()
    return ManagerTemplates.call_result_unknown()
```

**Добавить новые шаблоны:**
```python
@staticmethod
def call_result_busy() -> str:
    return _t(
        ru="\U0001f4de Абонент занят, перезвоните через пару минут",
        uz="\U0001f4de Abonent band, bir necha daqiqadan so\u2018ng qayta qo\u2018ng\u2018iroq qiling",
    )

@staticmethod
def call_result_no_answer() -> str:
    return _t(
        ru="\U0001f4f5 Абонент не ответил, можете перезвонить",
        uz="\U0001f4f5 Abonent javob bermadi, qayta qo\u2018ng\u2018iroq qilishingiz mumkin",
    )

@staticmethod
def call_result_cancel() -> str:
    return _t(
        ru="\U0001f4f5 Звонок прервался, можете перезвонить",
        uz="\U0001f4f5 Qo\u2018ng\u2018iroq uzildi, qayta qo\u2018ng\u2018iroq qilishingiz mumkin",
    )

@staticmethod
def call_result_unknown() -> str:
    return _t(
        ru="\U0001f4f5 Не дозвонилась",
        uz="\U0001f4f5 Javob bermadi",
    )

@staticmethod
def btn_retry_call() -> str:
    return _t(ru="\U0001f504 Перезвонить", uz="\U0001f504 Qayta qo\u2018ng\u2018iroq")
```

**Step 4: Run tests**

Run: `pytest tests/templates/test_manager_templates.py -v`
Expected: PASS

**Step 5: Commit**

```bash
git add call_bot/features/trainee/templates.py tests/templates/test_manager_templates.py
git commit -m "feat(phase27): update templates — unitalk_state texts, status icons, retry button"
```

---

### Task 5: Добавить `check_call_history()` в `UnitalkService` + протокол

**Files:**
- Modify: `call_bot/services/unitalk_service.py`
- Modify: `call_bot/services/protocols.py`
- Modify: `call_bot/providers/unitalk.py`
- Test: `tests/services/test_unitalk_history.py` (новый)

**Step 1: Write failing tests**

```python
# tests/services/test_unitalk_history.py
"""Tests for UnitalkService.check_call_history() — pull API fallback."""
import httpx
import pytest
from unittest.mock import AsyncMock, MagicMock

from call_bot.services.unitalk_service import CallHistoryResult, UnitalkService


class TestCheckCallHistory:
    @pytest.fixture
    def service(self) -> UnitalkService:
        client = AsyncMock(spec=httpx.AsyncClient)
        return UnitalkService(
            client=client,
            api_url="https://api.unitalk.cloud",
            api_token="token",
        )

    @pytest.mark.asyncio
    async def test_returns_result_when_call_found(self, service: UnitalkService) -> None:
        response = MagicMock(spec=httpx.Response)
        response.status_code = 200
        response.json.return_value = {
            "data": [{"state": "ANSWER", "secondsTalk": 15}],
        }
        service._client.post.return_value = response

        result = await service.check_call_history(
            phone="+79001234567", since=1709640000.0,
        )
        assert result is not None
        assert result.unitalk_state == "ANSWER"
        assert result.seconds_talk == 15

    @pytest.mark.asyncio
    async def test_returns_none_when_no_records(self, service: UnitalkService) -> None:
        response = MagicMock(spec=httpx.Response)
        response.status_code = 200
        response.json.return_value = {"data": []}
        service._client.post.return_value = response

        result = await service.check_call_history(
            phone="+79001234567", since=1709640000.0,
        )
        assert result is None

    @pytest.mark.asyncio
    async def test_returns_none_on_api_error(self, service: UnitalkService) -> None:
        """Swallows errors — best-effort fallback."""
        service._client.post.side_effect = httpx.ConnectError("timeout")

        result = await service.check_call_history(
            phone="+79001234567", since=1709640000.0,
        )
        assert result is None

    @pytest.mark.asyncio
    async def test_returns_none_on_non_200(self, service: UnitalkService) -> None:
        response = MagicMock(spec=httpx.Response)
        response.status_code = 500
        service._client.post.return_value = response

        result = await service.check_call_history(
            phone="+79001234567", since=1709640000.0,
        )
        assert result is None
```

**Step 2: Run tests to verify they fail**

Run: `pytest tests/services/test_unitalk_history.py -v`

**Step 3: Implement `CallHistoryResult` and `check_call_history()`**

`call_bot/services/unitalk_service.py` — добавить dataclass в начало файла:
```python
from dataclasses import dataclass
from datetime import UTC, datetime

@dataclass(frozen=True, slots=True)
class CallHistoryResult:
    """Result from Unitalk call history pull API."""
    unitalk_state: str
    seconds_talk: int
```

Метод в `UnitalkService` (после `direct_call`):
```python
async def check_call_history(
    self,
    *,
    phone: str,
    since: float,
) -> CallHistoryResult | None:
    """Check Unitalk call history for a completed call.

    Returns CallHistoryResult if call found, None otherwise.
    Swallows all errors — this is a best-effort fallback.
    """
    date_from = datetime.fromtimestamp(since, tz=UTC).strftime("%Y-%m-%d %H:%M:%S")
    try:
        response = await self._client.post(
            f"{self._api_url}/api/history/get",
            json={"exactPhone": [phone], "dateFrom": date_from},
            headers={"Authorization": self._api_token},
        )
    except Exception:
        logger.warning("history_request_error", phone_suffix=phone[-4:])
        return None

    if response.status_code != 200:
        logger.warning("history_request_failed", status=response.status_code)
        return None

    data = response.json().get("data", [])
    if not data:
        logger.debug("history_not_found", phone_suffix=phone[-4:])
        return None

    record = data[0]
    result = CallHistoryResult(
        unitalk_state=record["state"],
        seconds_talk=record.get("secondsTalk", 0),
    )
    logger.info("history_found", unitalk_state=result.unitalk_state)
    return result
```

**Logging notes:**
- `phone_suffix=phone[-4:]` — last 4 digits only, no PII (per `logging.md` #4)
- `history_request_error` at `warning` — expected failure, not `exception` (per "log OR raise" rule — we handle it by returning None)
- try block scoped ONLY to `self._client.post()` — per `try-except` skill #2 "tightly scoped"
- `response.json().get("data", [])` is outside try block — if this fails, it's a bug in Unitalk's response format, should propagate (caught by outer `except Exception` in the caller if needed)

Wait — `response.json()` could raise if non-JSON body. Let me scope it:

```python
    try:
        data = response.json().get("data", [])
    except (ValueError, KeyError):
        logger.warning("history_invalid_response", status=response.status_code)
        return None
```

Actually, `response.json()` can raise `ValueError` (non-JSON body). This is external data, so try/except is appropriate here per `try-except` skill check #1A (external state). Scoping tightly:

```python
    if response.status_code != 200:
        logger.warning("history_request_failed", status=response.status_code)
        return None

    try:
        data = response.json().get("data", [])
    except (ValueError, KeyError):
        logger.warning("history_invalid_response")
        return None

    if not data:
        logger.debug("history_not_found", phone_suffix=phone[-4:])
        return None
```

**Step 4: Add protocol + DI**

`call_bot/services/protocols.py` — add TYPE_CHECKING import and protocol:
```python
if TYPE_CHECKING:
    from call_bot.services.unitalk_service import CallHistoryResult

@runtime_checkable
class CallHistoryChecker(Protocol):
    """Polling fallback — check Unitalk call history."""
    async def check_call_history(
        self, *, phone: str, since: float,
    ) -> CallHistoryResult | None: ...
```

`call_bot/providers/unitalk.py` — update `AnyOf`:
```python
from call_bot.services.protocols import CallHistoryChecker, CallInitiator

def unitalk_service(
    self,
    client: httpx.AsyncClient,
    settings: Settings,
) -> AnyOf[UnitalkService, CallInitiator, CallHistoryChecker]:
    return UnitalkService(
        client=client,
        api_url=settings.unitalk_api_url,
        api_token=settings.unitalk_api_token,
    )
```

**Step 5: Run tests**

Run: `pytest tests/services/test_unitalk_history.py -v`
Expected: PASS

**Step 6: Commit**

```bash
git add call_bot/services/unitalk_service.py call_bot/services/protocols.py call_bot/providers/unitalk.py tests/services/test_unitalk_history.py
git commit -m "feat(phase27): add check_call_history() pull API fallback + CallHistoryChecker protocol"
```

---

### Task 6: Polling task `_await_call_result` в `contact_card.py`

**Files:**
- Modify: `call_bot/features/trainee/dialog/windows/contact_card.py`
- Test: `tests/features/test_polling_fallback.py` (новый)

**Step 1: Write failing tests**

```python
# tests/features/test_polling_fallback.py
"""Tests for _await_call_result polling task."""
import pytest
from unittest.mock import AsyncMock

from call_bot.features.trainee.dialog.windows.contact_card import _await_call_result
from call_bot.services.unitalk_service import CallHistoryResult
from call_bot.services.webhook_result_store import CallResult


class TestAwaitCallResult:
    @pytest.mark.asyncio
    async def test_stops_when_redis_has_result(self) -> None:
        """Webhook arrived -> Redis has result -> polling stops, triggers bg.update."""
        peeker = AsyncMock()
        peeker.peek_results.return_value = {
            42: CallResult(unitalk_state="ANSWER", seconds_talk=10),
        }
        history_checker = AsyncMock()
        bg = AsyncMock()

        await _await_call_result(
            telegram_id=111,
            contact_id=42,
            phone="+79001234567",
            call_initiated_at=1709640000.0,
            result_peeker=peeker,
            history_checker=history_checker,
            bg=bg,
            poll_interval=0.01,
        )

        history_checker.check_call_history.assert_not_called()
        bg.update.assert_awaited_once_with({})

    @pytest.mark.asyncio
    async def test_falls_back_to_pull_api_when_redis_empty(self) -> None:
        """No webhook -> Redis empty -> pull API found -> store + bg.update."""
        peeker = AsyncMock()
        peeker.peek_results.return_value = {}
        writer = AsyncMock()
        history_checker = AsyncMock()
        history_checker.check_call_history.return_value = CallHistoryResult(
            unitalk_state="BUSY", seconds_talk=0,
        )
        bg = AsyncMock()

        await _await_call_result(
            telegram_id=111,
            contact_id=42,
            phone="+79001234567",
            call_initiated_at=1709640000.0,
            result_peeker=peeker,
            result_writer=writer,
            history_checker=history_checker,
            bg=bg,
            poll_interval=0.01,
        )

        writer.store_result.assert_awaited_once_with(
            telegram_id=111,
            contact_id=42,
            unitalk_state="BUSY",
            seconds_talk=0,
        )
        bg.update.assert_awaited_once_with({})

    @pytest.mark.asyncio
    async def test_continues_polling_when_call_still_active(self) -> None:
        """No webhook, pull API returns None -> polls again until result found."""
        call_count = 0

        async def _peek(tid: int) -> dict:
            nonlocal call_count
            call_count += 1
            if call_count >= 3:
                return {42: CallResult(unitalk_state="ANSWER", seconds_talk=20)}
            return {}

        peeker = AsyncMock()
        peeker.peek_results.side_effect = _peek
        history_checker = AsyncMock()
        history_checker.check_call_history.return_value = None
        bg = AsyncMock()

        await _await_call_result(
            telegram_id=111,
            contact_id=42,
            phone="+79001234567",
            call_initiated_at=1709640000.0,
            result_peeker=peeker,
            history_checker=history_checker,
            bg=bg,
            poll_interval=0.01,
        )

        assert history_checker.check_call_history.call_count == 2
        bg.update.assert_awaited_once_with({})

    @pytest.mark.asyncio
    async def test_suppresses_errors_gracefully(self) -> None:
        """Redis error during poll -> continues polling, doesn't crash."""
        call_count = 0

        async def _peek(tid: int) -> dict:
            nonlocal call_count
            call_count += 1
            if call_count == 1:
                raise ConnectionError("Redis down")
            return {42: CallResult(unitalk_state="NO_ANSWER", seconds_talk=0)}

        peeker = AsyncMock()
        peeker.peek_results.side_effect = _peek
        history_checker = AsyncMock()
        bg = AsyncMock()

        await _await_call_result(
            telegram_id=111,
            contact_id=42,
            phone="+79001234567",
            call_initiated_at=1709640000.0,
            result_peeker=peeker,
            history_checker=history_checker,
            bg=bg,
            poll_interval=0.01,
        )

        assert call_count == 2
        bg.update.assert_awaited_once_with({})
```

**Step 2: Run tests to verify they fail**

Run: `pytest tests/features/test_polling_fallback.py -v`

**Step 3: Implement `_await_call_result`**

`call_bot/features/trainee/dialog/windows/contact_card.py`:

```python
from call_bot.services.protocols import (
    CallHistoryChecker,
    CallInitiator,
    WebhookResultConsumer,
    WebhookResultPeeker,
    WebhookResultWriter,
)

_POLL_INTERVAL = 30  # seconds between polls

async def _await_call_result(
    *,
    telegram_id: int,
    contact_id: int,
    phone: str,
    call_initiated_at: float,
    result_peeker: WebhookResultPeeker,
    history_checker: CallHistoryChecker,
    bg: BaseDialogManager,
    result_writer: WebhookResultWriter | None = None,
    poll_interval: float = _POLL_INTERVAL,
) -> None:
    """Poll for call result — fallback when webhook is lost.

    Loop:
    1. Peek Redis (webhook may have arrived) — does NOT consume
    2. If empty, check pull API
    3. If pull API found result, write to Redis + bg.update()
    """
    logger.info("poll_started", contact_id=contact_id, telegram_id=telegram_id)
    while True:
        await asyncio.sleep(poll_interval)
        try:
            # 1. Peek Redis — webhook may have arrived
            results = await result_peeker.peek_results(telegram_id)
            if contact_id in results:
                logger.info("poll_webhook_found", contact_id=contact_id)
                with contextlib.suppress(Exception):
                    await bg.update({})
                return

            # 2. Check pull API — call completed but webhook lost?
            history = await history_checker.check_call_history(
                phone=phone, since=call_initiated_at,
            )
            if history is not None:
                logger.info(
                    "poll_api_found",
                    contact_id=contact_id,
                    unitalk_state=history.unitalk_state,
                )
                # Write result to Redis for getter to consume
                if result_writer is not None:
                    await result_writer.store_result(
                        telegram_id=telegram_id,
                        contact_id=contact_id,
                        unitalk_state=history.unitalk_state,
                        seconds_talk=history.seconds_talk,
                    )
                with contextlib.suppress(Exception):
                    await bg.update({})
                return

            # 3. Call still active — continue polling
        except asyncio.CancelledError:
            raise  # Always re-raise CancelledError (per async skill)
        except Exception:
            logger.warning("poll_error", contact_id=contact_id)
            # Continue polling on transient error
```

**Async pattern notes:**
- `except asyncio.CancelledError: raise` — per `async.md` #7, always re-raise
- `except Exception` after — catches transient errors only, continues polling
- `contextlib.suppress(Exception)` on `bg.update()` — best-effort, matches existing pattern
- `poll_interval` param for testability (0.01s in tests)

**Error handling notes:**
- `peek_results` failure → caught by outer `except Exception`, logged, continues
- `check_call_history` swallows its own errors internally (returns None)
- `store_result` failure → caught by outer `except Exception`, logged, continues (webhook might still arrive)
- No PII in logs — only `contact_id`, `telegram_id`

**Step 4: Run tests**

Run: `pytest tests/features/test_polling_fallback.py -v`
Expected: PASS

**Step 5: Commit**

```bash
git add call_bot/features/trainee/dialog/windows/contact_card.py tests/features/test_polling_fallback.py
git commit -m "feat(phase27): add polling fallback _await_call_result"
```

---

### Task 7: Переписать `contact_card_getter_impl` — новые состояния

**Files:**
- Modify: `call_bot/features/trainee/dialog/windows/contact_card.py`
- Modify: `tests/features/test_contact_card.py`

**Step 1: Update tests for new states**

All `BatchEntry` in tests: `call_state` → `unitalk_state`. All `CallResult(call_state=...)` → `CallResult(unitalk_state=...)`.

**Delete** `TestContactCardGetterManualState` (MANUAL removed).

**Add** new test classes:
```python
_RETRYABLE_STATES = frozenset({"BUSY", "NO_ANSWER", "CANCEL"})

class TestContactCardGetterDoneReached:
    """DONE_REACHED: unitalk_state=ANSWER."""
    @pytest.mark.asyncio
    async def test_answer_shows_reached(self) -> None:
        reader = AsyncMock()
        reader.get_by_id.return_value = _make_contact()
        batch: list[BatchEntry] = [
            {"contact_id": 42, "unitalk_state": "ANSWER", "seconds_talk": 15},
        ]
        result = await contact_card_getter_impl(
            contact_id=42, reader=reader, batch=batch,
            result_store=_empty_store(), telegram_id=111,
        )
        assert result["has_result"] is True
        assert result["show_retry"] is False
        assert result["show_call"] is False

class TestContactCardGetterDoneRetry:
    """DONE_RETRY: BUSY/NO_ANSWER/CANCEL with retry_count < 2."""
    @pytest.mark.asyncio
    async def test_busy_shows_retry_button(self) -> None:
        reader = AsyncMock()
        reader.get_by_id.return_value = _make_contact()
        batch: list[BatchEntry] = [
            {"contact_id": 42, "unitalk_state": "BUSY", "retry_count": 0},
        ]
        result = await contact_card_getter_impl(
            contact_id=42, reader=reader, batch=batch,
            result_store=_empty_store(), telegram_id=111,
        )
        assert result["has_result"] is True
        assert result["show_retry"] is True

    @pytest.mark.asyncio
    async def test_no_answer_shows_retry(self) -> None:
        reader = AsyncMock()
        reader.get_by_id.return_value = _make_contact()
        batch: list[BatchEntry] = [
            {"contact_id": 42, "unitalk_state": "NO_ANSWER", "retry_count": 1},
        ]
        result = await contact_card_getter_impl(
            contact_id=42, reader=reader, batch=batch,
            result_store=_empty_store(), telegram_id=111,
        )
        assert result["show_retry"] is True

    @pytest.mark.asyncio
    async def test_retry_limit_hides_button(self) -> None:
        reader = AsyncMock()
        reader.get_by_id.return_value = _make_contact()
        batch: list[BatchEntry] = [
            {"contact_id": 42, "unitalk_state": "BUSY", "retry_count": 2},
        ]
        result = await contact_card_getter_impl(
            contact_id=42, reader=reader, batch=batch,
            result_store=_empty_store(), telegram_id=111,
        )
        assert result["show_retry"] is False

class TestContactCardGetterDoneUnknown:
    """DONE_UNKNOWN: unknown unitalk_state — no retry."""
    @pytest.mark.asyncio
    async def test_unknown_state_no_retry(self) -> None:
        reader = AsyncMock()
        reader.get_by_id.return_value = _make_contact()
        batch: list[BatchEntry] = [
            {"contact_id": 42, "unitalk_state": "SOMETHING_WEIRD"},
        ]
        result = await contact_card_getter_impl(
            contact_id=42, reader=reader, batch=batch,
            result_store=_empty_store(), telegram_id=111,
        )
        assert result["has_result"] is True
        assert result["show_retry"] is False
```

**Step 2: Run tests to verify failures**

Run: `pytest tests/features/test_contact_card.py -v`

**Step 3: Rewrite getter state machine**

Key changes in `contact_card_getter_impl`:

```python
_RETRYABLE_STATES = frozenset({"BUSY", "NO_ANSWER", "CANCEL"})
_MAX_RETRIES = 2

async def contact_card_getter_impl(
    *,
    contact_id: int,
    reader: ContactByIdReader,
    batch: list[BatchEntry],
    result_store: WebhookResultConsumer,
    telegram_id: int,
    now: float | None = None,
) -> dict[str, object]:
    # ... ContactNotFoundError handling same as before but with unitalk_state ...

    # Merge pending webhook results
    try:
        results = await result_store.consume_results(telegram_id)
    except Exception:
        logger.warning("consume_results_failed", telegram_id=telegram_id)
        results = {}
    for entry in batch:
        cid = entry["contact_id"]
        if (r := results.get(cid)) is not None:
            entry["unitalk_state"] = r.unitalk_state
            entry["seconds_talk"] = r.seconds_talk

    # Find this contact's entry
    unitalk_state: str | None = None
    seconds_talk: int = 0
    call_initiated_at: float | None = None
    retry_count: int = 0
    for entry in batch:
        if entry["contact_id"] == contact_id:
            unitalk_state = entry.get("unitalk_state")
            seconds_talk = entry.get("seconds_talk", 0)
            call_initiated_at = entry.get("call_initiated_at")
            retry_count = entry.get("retry_count", 0)
            break

    # ... build card_text same as before ...

    # DONE states (unitalk_state is set)
    if unitalk_state is not None:
        result_text = ManagerTemplates.call_result_text(
            unitalk_state=unitalk_state, seconds_talk=seconds_talk,
        )
        show_retry = (
            unitalk_state in _RETRYABLE_STATES and retry_count < _MAX_RETRIES
        )
        return {
            "contact_id": contact.id,
            "phone": contact.phone,
            "name": contact.name or contact.phone,
            "card_text": card_text,
            "has_result": True,
            "show_call": False,
            "show_retry": show_retry,
            "is_calling": False,
            "show_back": True,
            "result_text": result_text,
        }

    # CALLING state (call_initiated_at set, waiting for result)
    if call_initiated_at is not None:
        return {
            "contact_id": contact.id,
            "phone": contact.phone,
            "name": contact.name or contact.phone,
            "card_text": card_text,
            "has_result": False,
            "show_call": False,
            "show_retry": False,
            "is_calling": True,
            "show_back": False,
            "calling_text": ManagerTemplates.call_in_progress(),
        }

    # INITIAL state
    return {
        "contact_id": contact.id,
        "phone": contact.phone,
        "name": contact.name or contact.phone,
        "card_text": card_text,
        "has_result": False,
        "show_call": True,
        "show_retry": False,
        "is_calling": False,
        "show_back": True,
    }
```

**Key differences from old code:**
- No MANUAL state (no `show_manual`, no `_CALL_TIMEOUT` for MANUAL transition)
- CALLING state has no timeout — stays until webhook/polling resolves
- `show_retry` replaces `show_manual`
- `time.time()` for `now` default (was `time.monotonic()`)
- ContactNotFoundError return dict: `"show_retry": False` added

**Step 4: Run tests**

Run: `pytest tests/features/test_contact_card.py -v`
Expected: PASS

**Step 5: Commit**

```bash
git add call_bot/features/trainee/dialog/windows/contact_card.py tests/features/test_contact_card.py
git commit -m "feat(phase27): rewrite getter — unitalk_state states, show_retry, remove MANUAL"
```

---

### Task 8: Обновить `on_call` — `time.time()` + polling task вместо `_delayed_redraw`

**Files:**
- Modify: `call_bot/features/trainee/dialog/windows/contact_card.py`
- Modify: `call_bot/features/trainee/handlers/start.py`

**Step 1: Update `on_call` wrapper**

```python
@inject
async def on_call(
    callback: CallbackQuery,
    _widget: Button,
    dialog_manager: DialogManager,
    call_initiator: FromDishka[CallInitiator],
    history_checker: FromDishka[CallHistoryChecker],
    result_peeker: FromDishka[WebhookResultPeeker],
    result_writer: FromDishka[WebhookResultWriter],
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
        return

    now = time.time()  # was time.monotonic()
    batch: list[BatchEntry] = dialog_manager.dialog_data["batch"]
    for entry in batch:
        if entry["contact_id"] == contact_id:
            entry["call_initiated_at"] = now
            break

    # Persist in FSM context (survives RESET_STACK from /start)
    fsm_context: FSMContext | None = dialog_manager.middleware_data.get("state")
    if fsm_context is not None:
        await fsm_context.update_data(call_initiated_at=now)

    await callback.answer(ManagerTemplates.call_initiated())
    logger.info(
        "call_initiated_by_trainee",
        contact_id=contact_id,
        telegram_id=callback.from_user.id,
    )

    # Launch polling fallback (replaces _delayed_redraw)
    bg = dialog_manager.bg()
    task = asyncio.create_task(
        _await_call_result(
            telegram_id=callback.from_user.id,
            contact_id=contact_id,
            phone=phone,
            call_initiated_at=now,
            result_peeker=result_peeker,
            result_writer=result_writer,
            history_checker=history_checker,
            bg=bg,
        )
    )
    _pending.add(task)
    task.add_done_callback(_pending.discard)
```

**DI note:** `result_peeker` and `result_writer` are both `WebhookResultStore` in DI (same instance, different protocols via `AnyOf`). The DI container resolves them from the request scope. Since `_await_call_result` runs as a background task outside request scope, we pass already-resolved instances via closure — this is safe because `WebhookResultStore` is APP-scoped (lives for the entire app lifetime).

**Step 2: Update `start.py` — `time.monotonic()` → `time.time()`**

`call_bot/features/trainee/handlers/start.py`:
```python
# Line 45: change time.monotonic() to time.time()
elapsed = time.time() - call_initiated_at
```

**Step 3: Run tests**

Run: `pytest tests/features/test_contact_card.py tests/features/test_start_handler.py -v`
Expected: PASS

**Step 4: Commit**

```bash
git add call_bot/features/trainee/dialog/windows/contact_card.py call_bot/features/trainee/handlers/start.py
git commit -m "feat(phase27): on_call uses time.time() + polling task, remove _delayed_redraw"
```

---

### Task 9: Добавить кнопку "Перезвонить" + `on_retry` handler

**Files:**
- Modify: `call_bot/features/trainee/dialog/windows/contact_card.py`
- Modify: `call_bot/features/trainee/dialog/__init__.py`
- Test: `tests/features/test_retry_call.py` (новый)

**Step 1: Write failing tests**

```python
# tests/features/test_retry_call.py
"""Tests for retry call handler."""
from call_bot.features.trainee.dialog.windows.contact_card import on_retry_impl
from call_bot.features.trainee.types import BatchEntry


class TestOnRetryImpl:
    def test_resets_batch_entry(self) -> None:
        batch: list[BatchEntry] = [
            {
                "contact_id": 42,
                "unitalk_state": "BUSY",
                "call_initiated_at": 1234.0,
                "retry_count": 0,
            },
        ]
        on_retry_impl(batch=batch, contact_id=42)

        entry = batch[0]
        assert entry["unitalk_state"] is None
        assert "call_initiated_at" not in entry
        assert "seconds_talk" not in entry
        assert entry["retry_count"] == 1

    def test_increments_retry_count(self) -> None:
        batch: list[BatchEntry] = [
            {"contact_id": 42, "unitalk_state": "NO_ANSWER", "retry_count": 1},
        ]
        on_retry_impl(batch=batch, contact_id=42)
        assert batch[0]["retry_count"] == 2

    def test_does_not_affect_other_entries(self) -> None:
        batch: list[BatchEntry] = [
            {"contact_id": 41, "unitalk_state": "ANSWER"},
            {"contact_id": 42, "unitalk_state": "CANCEL", "retry_count": 0},
        ]
        on_retry_impl(batch=batch, contact_id=42)
        assert batch[0]["unitalk_state"] == "ANSWER"
        assert batch[1]["unitalk_state"] is None

    def test_default_retry_count(self) -> None:
        """Entry without retry_count starts at 0 and increments to 1."""
        batch: list[BatchEntry] = [
            {"contact_id": 42, "unitalk_state": "BUSY"},
        ]
        on_retry_impl(batch=batch, contact_id=42)
        assert batch[0]["retry_count"] == 1
```

**Step 2: Run tests to verify failure**

Run: `pytest tests/features/test_retry_call.py -v`

**Step 3: Implement**

`contact_card.py`:
```python
def on_retry_impl(*, batch: list[BatchEntry], contact_id: int) -> None:
    """Reset batch entry for retry — pure logic, testable."""
    for entry in batch:
        if entry["contact_id"] == contact_id:
            entry["unitalk_state"] = None
            entry.pop("call_initiated_at", None)
            entry.pop("seconds_talk", None)
            entry["retry_count"] = entry.get("retry_count", 0) + 1
            break


async def on_retry(
    _callback: CallbackQuery,
    _widget: Button,
    dialog_manager: DialogManager,
) -> None:
    """on_click for retry button — reset to INITIAL."""
    contact_id: int = dialog_manager.dialog_data["contact_id"]
    batch: list[BatchEntry] = dialog_manager.dialog_data["batch"]
    on_retry_impl(batch=batch, contact_id=contact_id)
    logger.info(
        "retry_call",
        contact_id=contact_id,
        retry_count=next(
            (e.get("retry_count", 0) for e in batch if e["contact_id"] == contact_id),
            0,
        ),
    )


RETRY_BUTTON = Button(
    text=Const(ManagerTemplates.btn_retry_call()),
    id="retry_call",
    on_click=on_retry,
    when="show_retry",
)
```

**Step 4: Update `dialog/__init__.py`**

Remove `REACHED_BUTTON`, `NOT_REACHED_BUTTON` imports. Add `RETRY_BUTTON`:
```python
from call_bot.features.trainee.dialog.windows.contact_card import (
    BACK_BUTTON,
    CALL_BUTTON,
    RETRY_BUTTON,
    contact_card_getter,
)

# In create_dialog():
Window(
    Format("{card_text}"),
    Format("\n{calling_text}", when="is_calling"),
    Format("\n{result_text}", when="has_result"),
    CALL_BUTTON,
    RETRY_BUTTON,
    BACK_BUTTON,
    getter=contact_card_getter,
    state=ManagerSG.contact_card,
),
```

**Step 5: Run tests**

Run: `pytest tests/features/test_retry_call.py -v`
Expected: PASS

**Step 6: Commit**

```bash
git add call_bot/features/trainee/dialog/windows/contact_card.py call_bot/features/trainee/dialog/__init__.py tests/features/test_retry_call.py
git commit -m "feat(phase27): add retry button + on_retry handler, remove reached/not_reached"
```

---

### Task 10: Обновить `batch_list.py` — `call_state` → `unitalk_state`

**Files:**
- Modify: `call_bot/features/trainee/dialog/windows/batch_list.py`
- Modify: `tests/features/test_batch_list.py`

**Step 1: Update batch_list.py**

Replace all `call_state` → `unitalk_state`:
- `entry["call_state"]` → `entry["unitalk_state"]`
- `entry['call_state']` → `entry['unitalk_state']`
- `BatchEntry(contact_id=c.id, call_state=None)` → `BatchEntry(contact_id=c.id, unitalk_state=None)`
- Webhook merge: `entry["call_state"] = r.call_state` → `entry["unitalk_state"] = r.unitalk_state`
- Processed count: `e["call_state"] is not None` → `e["unitalk_state"] is not None`

**Step 2: Update tests**

`tests/features/test_batch_list.py` — same replacements in all batch entries.

**Step 3: Run tests**

Run: `pytest tests/features/test_batch_list.py -v`
Expected: PASS

**Step 4: Commit**

```bash
git add call_bot/features/trainee/dialog/windows/batch_list.py tests/features/test_batch_list.py
git commit -m "refactor(phase27): batch_list call_state -> unitalk_state"
```

---

### Task 11: Удалить мёртвый код

**Files:**
- Modify: `call_bot/features/trainee/dialog/windows/contact_card.py`
- Modify: `call_bot/features/trainee/templates.py`
- Modify: `call_bot/webhook/unitalk.py`

**Step 1: Remove dead code**

**`contact_card.py`:**
- Delete `_delayed_redraw()` function
- Delete `_CALL_TIMEOUT` constant
- Delete `on_reached()`, `on_not_reached()` handlers
- Delete `_record_result()` function
- Delete `REACHED_BUTTON`, `NOT_REACHED_BUTTON` widgets

**`templates.py`:**
- Delete `call_manual_prompt()` method
- Delete `btn_reached()` method
- Delete `btn_not_reached()` method
- Delete `call_result_not_reached()` method (replaced by `call_result_unknown()`)

**`webhook/unitalk.py`:**
- Delete `_ANSWER_STATE` constant
- Delete `_map_call_state()` function

**Step 2: Run full test suite**

Run: `pytest --tb=short -q`
Expected: ALL PASS

**Step 3: Commit**

```bash
git add -A
git commit -m "refactor(phase27): remove dead code — MANUAL state, _delayed_redraw, manual buttons"
```

---

### Task 12: Обновить `tests/features/test_call_result.py` и `tests/scenarios/test_manager_flow.py`

**Files:**
- Modify: `tests/features/test_call_result.py`
- Modify: `tests/scenarios/test_manager_flow.py`
- Modify: `tests/mock_server.py` (add `assert_last_bot_message_has_no_button`)

**Step 1: Update test_call_result.py**

Delete `_record_result` tests (function removed). Or repurpose for testing new flow.
All `call_state` → `unitalk_state` in batch entries and `CallResult` constructors.

**Step 2: Update scenario tests**

All `CallResult(call_state=...)` → `CallResult(unitalk_state=...)`.

Add new scenarios:
```python
class TestManagerCallResults:
    """Phase 27: automatic call result states."""

    @pytest.mark.asyncio
    async def test_answer_shows_reached_no_retry(self, dp, holder) -> None:
        """ANSWER -> result text, К списку, no Перезвонить."""
        # ... setup, /start, onboarding, contact, call ...
        # consume_results returns CallResult(unitalk_state="ANSWER", seconds_talk=15)
        # assert: has "К списку", no "Перезвонить"
        pass

    @pytest.mark.asyncio
    async def test_busy_shows_retry_button(self, dp, holder) -> None:
        """BUSY -> Перезвонить + К списку."""
        pass

    @pytest.mark.asyncio
    async def test_unknown_state_no_retry(self, dp, holder) -> None:
        """Unknown -> К списку only."""
        pass

class TestManagerRetryFlow:
    @pytest.mark.asyncio
    async def test_retry_resets_to_initial(self, dp, holder) -> None:
        """Перезвонить -> INITIAL -> Позвонить visible."""
        pass

    @pytest.mark.asyncio
    async def test_retry_limit_reached(self, dp, holder) -> None:
        """2 retries -> no Перезвонить button."""
        pass

class TestManagerBatchIcons:
    @pytest.mark.asyncio
    async def test_answer_icon(self, dp, holder) -> None:
        """ANSWER -> ✅ in batch list."""
        pass

    @pytest.mark.asyncio
    async def test_no_answer_icon(self, dp, holder) -> None:
        """NO_ANSWER -> 📵 in batch list."""
        pass
```

**Step 3: Add `assert_last_bot_message_has_no_button` to mock_server**

```python
def assert_last_bot_message_has_no_button(self, text_substring: str) -> None:
    """Assert the last bot message does NOT have a button containing text."""
    last = self.get_last_bot_message()
    assert last is not None
    if last.reply_markup and hasattr(last.reply_markup, "inline_keyboard"):
        for row in last.reply_markup.inline_keyboard:
            for btn in row:
                assert text_substring not in btn.text, (
                    f"Button '{btn.text}' contains '{text_substring}' but should not"
                )
```

**Step 4: Run tests**

Run: `pytest tests/scenarios/test_manager_flow.py tests/features/test_call_result.py -v`
Expected: PASS

**Step 5: Commit**

```bash
git add tests/
git commit -m "test(phase27): update scenarios + call_result tests for unitalk_state, add retry scenarios"
```

---

### Task 13: Post-work — /lint + /test + /test-quality + /audit + /commit + /progress

**Step 1:** `/lint` — ruff + mypy + PyCharm diagnostics, fix all
**Step 2:** `/test` — run full suite, fix failures
**Step 3:** `/test-quality` — hypothesis + mutmut
**Step 4:** `/audit` — complexity, dead code, security, typing
**Step 5:** `/commit` — final commit
**Step 6:** `/progress` — update PROGRESS.md

---

## Dependency Graph

```
Task 1 (CallResult + store + peek) ─┐
Task 2 (BatchEntry)                  ├─ Task 7 (getter rewrite)
Task 3 (webhook handler)            ─┤     │
Task 4 (templates)                   ─┤     ├─ Task 8 (on_call + polling) ─ Task 9 (retry) ─ Task 10 (batch_list) ─ Task 11 (cleanup) ─ Task 12 (scenarios) ─ Task 13
Task 5 (pull API + protocol)         ─┤     │
Task 6 (polling impl)               ─┘     │
```

Tasks 1-6: independent, can run in parallel.
Tasks 7-13: sequential.

## Key Risks and Mitigations

1. **Polling DI scope:** `_await_call_result` runs outside request scope. Mitigation: `WebhookResultStore` is APP-scoped — already-resolved instances passed via closure are safe.
2. **`peek_results` vs `consume_results`:** polling must NOT consume — only peek. Getter consumes on render. New `peek_results()` method reads without deleting.
3. **`time.monotonic()` → `time.time()`:** Must update BOTH `contact_card.py` AND `start.py` (call protection). Tests using `time.monotonic()` must switch to `time.time()`.
4. **Existing tests:** ~20+ test files reference `call_state`. Mass rename to `unitalk_state`.
5. **`_record_result` removal:** Called by `on_reached`/`on_not_reached` which are removed. Getter merge handles result application. Verify no other callers.

## Skills Used for Verification
- **error-handling-patterns** — verified: `check_call_history` swallows errors with log (graceful degradation), `_await_call_result` re-raises CancelledError, scoped try/except
- **structured-logging** — verified: all new code has structlog events, snake_case names, structured kwargs, no PII (phone_suffix only last 4 digits), log OR raise pattern
- **async-python-patterns** — verified: polling task tracked in `_pending` set with `add_done_callback`, `CancelledError` re-raised, no fire-and-forget
- **try-except** — verified: try blocks tightly scoped (only external calls), `except Exception` only at boundaries (polling loop, getter), specific exceptions where possible (`ValueError`, `KeyError` for JSON parsing)
