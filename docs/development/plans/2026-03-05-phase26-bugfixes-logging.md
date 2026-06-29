# Phase 26 — Trainee Bugfixes + Error Handling + Structured Logging

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Fix 6 confirmed bugs (crashes), close 2 error handling gaps, add structured logging to all trainee and Unitalk modules, fill test coverage gaps.

**Architecture:** All fixes follow existing patterns — defensive `.get()` for FSM access, try/except with graceful degradation for Redis, `structlog.get_logger(__name__)` with structured kwargs. No new files or modules. No architecture changes.

**Tech Stack:** aiogram 3, aiogram-dialog, structlog, Redis, pytest, pytest-asyncio

---

## Task 1: Bug 1 — ContactNotFoundError missing `result_text` key

**Problem:** `contact_card_getter_impl` returns `has_result=True` in the `ContactNotFoundError` path (line 63) but does NOT include `result_text` key. The dialog widget `Format("\n{result_text}", when="has_result")` crashes on `format_map()` because the key is missing.

**Files:**
- Modify: `call_bot/features/trainee/dialog/windows/contact_card.py:58-68`
- Test: `tests/features/test_contact_card.py`

**Step 1: Write failing test**

Add assertion to existing test at line 121 and a new dedicated test:

```python
# In TestContactCardGetterInitialState, after line 143:
        assert "result_text" in result  # BUG: currently missing!
```

Also add a new test class:

```python
class TestContactCardGetterNotFoundState:
    """ContactNotFoundError path must include all keys required by widgets."""

    @pytest.mark.asyncio
    async def test_not_found_has_result_text_key(self) -> None:
        """Widget Format('{result_text}', when='has_result') needs this key."""
        reader = AsyncMock()
        reader.get_by_id.side_effect = ContactNotFoundError(contact_id=999)
        batch: list[BatchEntry] = [{"contact_id": 999, "call_state": None}]

        result = await contact_card_getter_impl(
            contact_id=999,
            reader=reader,
            batch=batch,
            result_store=_empty_store(),
            telegram_id=111,
        )

        assert result["has_result"] is True
        assert "result_text" in result
        assert isinstance(result["result_text"], str)
```

**Step 2: Run test to verify it fails**

Run: `python -m pytest tests/features/test_contact_card.py::TestContactCardGetterNotFoundState::test_not_found_has_result_text_key -v`
Expected: FAIL with `KeyError: 'result_text'` or `AssertionError`

**Step 3: Fix — add `result_text` to ContactNotFoundError return dict**

In `contact_card.py`, change the `except ContactNotFoundError` block (lines 58-68):

```python
    except ContactNotFoundError:
        return {
            "contact_id": contact_id,
            "phone": "",
            "name": "",
            "card_text": ManagerTemplates.contact_not_found(),
            "has_result": True,
            "result_text": "",  # Required by Format("{result_text}", when="has_result")
            "show_call": False,
            "show_manual": False,
            "is_calling": False,
            "show_back": True,
        }
```

**Step 4: Run tests to verify pass**

Run: `python -m pytest tests/features/test_contact_card.py -v`
Expected: ALL PASS

**Step 5: Commit**

```
fix: add missing result_text key to ContactNotFoundError path
```

---

## Task 2: Bug 2 — `on_new_batch` unhandled `BatchExhaustedError`

**Problem:** `on_new_batch` (batch_list.py:164) calls `batch_service.get_batch()` which raises `BatchExhaustedError` when DB has no more contacts. No try/except — handler crashes.

**Files:**
- Modify: `call_bot/features/trainee/dialog/windows/batch_list.py:155-168`
- Test: `tests/features/test_batch_list.py`

**Step 1: Write failing test**

```python
# In TestOnNewBatchLogic class, add:

    @pytest.mark.asyncio
    async def test_batch_exhausted_does_not_crash(self) -> None:
        """BatchExhaustedError -> no crash, batch unchanged."""
        batch_service = AsyncMock()
        batch_service.get_batch.side_effect = BatchExhaustedError()
        dialog_data: dict[str, Any] = {
            "batch": [{"contact_id": 10, "call_state": "reached"}],
            "last_contact_id": 20,
        }

        # Replicate on_new_batch logic with error handling
        last_id: int = dialog_data["last_contact_id"]
        try:
            contacts = await batch_service.get_batch(last_contact_id=last_id)
            dialog_data["batch"] = [
                BatchEntry(contact_id=c.id, call_state=None)
                for c in contacts
            ]
            dialog_data["last_contact_id"] = contacts[-1].id
        except BatchExhaustedError:
            pass  # Expected: handled gracefully

        # Batch unchanged
        assert len(dialog_data["batch"]) == 1
        assert dialog_data["batch"][0]["contact_id"] == 10
```

**Step 2: Run test to verify it passes** (this test validates the pattern, not the actual code)

Run: `python -m pytest tests/features/test_batch_list.py::TestOnNewBatchLogic -v`

**Step 3: Fix — wrap `on_new_batch` in try/except**

In `batch_list.py`, replace `on_new_batch` (lines 155-168):

```python
@inject
async def on_new_batch(
    callback: CallbackQuery,
    _widget: Button,
    dialog_manager: DialogManager,
    batch_service: FromDishka[BatchFetcher],
) -> None:
    """Fetch next circular batch and update FSM."""
    last_id: int = dialog_manager.dialog_data["last_contact_id"]
    try:
        contacts = await batch_service.get_batch(last_contact_id=last_id)
    except BatchExhaustedError:
        await callback.answer(
            ManagerTemplates.batch_empty(), show_alert=True,
        )
        return
    dialog_manager.dialog_data["batch"] = [
        BatchEntry(contact_id=c.id, call_state=None) for c in contacts
    ]
    dialog_manager.dialog_data["last_contact_id"] = contacts[-1].id
```

Note: `CallbackQuery` import already exists at line 7. `ManagerTemplates` already imported at line 15. `BatchExhaustedError` already imported at line 13.

**Step 4: Run tests**

Run: `python -m pytest tests/features/test_batch_list.py -v`
Expected: ALL PASS

**Step 5: Commit**

```
fix: handle BatchExhaustedError in on_new_batch with toast alert
```

---

## Task 3: Bug 3 + Bug 5 — Unsafe FSM access in `_record_result` and `on_call`

**Problem:** Both `on_call` (line 274) and `_record_result` (line 299) use `dialog_manager.middleware_data["state"]` which raises `KeyError` during `bg.update()` redraw (middleware_data has no "state" key). The correct pattern is already used in the getter at line 187: `dialog_manager.middleware_data.get("state")`.

**Files:**
- Modify: `call_bot/features/trainee/dialog/windows/contact_card.py:274,299`
- Test: `tests/features/test_contact_card.py`

**Step 1: Write failing tests**

```python
class TestRecordResultFsmGuard:
    """_record_result: middleware_data["state"] absent during bg.update()."""

    @pytest.mark.asyncio
    async def test_no_state_in_middleware_data_no_crash(self) -> None:
        """bg.update() context: no 'state' key -> skip FSM update, no crash."""
        dialog_manager = AsyncMock()
        dialog_manager.dialog_data = {
            "contact_id": 42,
            "batch": [{"contact_id": 42, "call_state": None}],
        }
        dialog_manager.middleware_data = {}  # bg.update() — no "state"

        # Should not raise KeyError
        await _record_result("reached", dialog_manager)

        assert dialog_manager.dialog_data["batch"][0]["call_state"] == "reached"
        dialog_manager.switch_to.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_with_state_clears_fsm(self) -> None:
        """Normal request: 'state' present -> FSM updated."""
        fsm_context = AsyncMock(spec=FSMContext)
        dialog_manager = AsyncMock()
        dialog_manager.dialog_data = {
            "contact_id": 42,
            "batch": [{"contact_id": 42, "call_state": None}],
        }
        dialog_manager.middleware_data = {"state": fsm_context}

        await _record_result("not_reached", dialog_manager)

        fsm_context.update_data.assert_awaited_once_with(call_initiated_at=None)
```

Add import for `_record_result`:
```python
from call_bot.features.trainee.dialog.windows.contact_card import (
    _CALL_TIMEOUT,
    _record_result,
    contact_card_getter_impl,
    on_call_impl,
)
```

**Step 2: Run test to verify it fails**

Run: `python -m pytest tests/features/test_contact_card.py::TestRecordResultFsmGuard::test_no_state_in_middleware_data_no_crash -v`
Expected: FAIL with `KeyError: 'state'`

**Step 3: Fix both unsafe accesses**

In `contact_card.py`, fix `_record_result` (line 299):

```python
async def _record_result(call_state: str, dialog_manager: DialogManager) -> None:
    """Update call_state in FSM batch, clear timer, switch to batch list."""
    contact_id: int = dialog_manager.dialog_data["contact_id"]
    batch: list[BatchEntry] = dialog_manager.dialog_data["batch"]
    for entry in batch:
        if entry["contact_id"] == contact_id:
            entry["call_state"] = call_state
            entry.pop("call_initiated_at", None)
            break
    # Clear call protection from FSM context (call is done)
    # middleware_data["state"] is absent during bg.update() redraw
    fsm_context: FSMContext | None = dialog_manager.middleware_data.get("state")
    if fsm_context is not None:
        await fsm_context.update_data(call_initiated_at=None)
    await dialog_manager.switch_to(ManagerSG.batch_list)
```

Fix `on_call` (line 274):

```python
    # Persist in FSM context (survives RESET_STACK from /start)
    # middleware_data["state"] is absent during bg.update() redraw
    fsm_context: FSMContext | None = dialog_manager.middleware_data.get("state")
    if fsm_context is not None:
        await fsm_context.update_data(call_initiated_at=now)
```

**Step 4: Run tests**

Run: `python -m pytest tests/features/test_contact_card.py -v`
Expected: ALL PASS

**Step 5: Commit**

```
fix: defensive FSM access in _record_result and on_call for bg.update() safety
```

---

## Task 4: Bug 4 — Webhook `store_result` unhandled

**Problem:** `handle_call_end` (webhook/unitalk.py:58) calls `store_result()` without try/except. Redis failure → 500 response → Unitalk retries indefinitely.

**Files:**
- Modify: `call_bot/webhook/unitalk.py:56-63`
- Test: `tests/webhook/test_unitalk_handler.py`

**Step 1: Write failing test**

```python
# In TestCallEndProcessing, add:

    @pytest.mark.asyncio
    async def test_returns_200_even_if_store_result_fails(self) -> None:
        """Redis down: store_result raises -> still return 200 (prevent Unitalk retries)."""
        store = AsyncMock()
        store.store_result.side_effect = ConnectionError("Redis down")
        app = _make_app(result_store=store)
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

Run: `python -m pytest tests/webhook/test_unitalk_handler.py::TestCallEndProcessing::test_returns_200_even_if_store_result_fails -v`
Expected: FAIL — `ConnectionError` propagates, response status 500

**Step 3: Fix — wrap store_result in try/except**

In `webhook/unitalk.py`, replace lines 56-69:

```python
    # 6. Map state and store result
    call_state = _map_call_state(payload.call.state)
    try:
        await request.app["result_store"].store_result(
            telegram_id=telegram_id,
            contact_id=contact_id,
            call_state=call_state,
            seconds_talk=payload.call.seconds_talk,
        )
    except Exception:
        logger.exception(
            "webhook_store_failed",
            telegram_id=telegram_id,
            contact_id=contact_id,
            call_state=call_state,
        )
        return web.Response(status=200)

    logger.info(
        "webhook_result_stored",
        contact_id=contact_id,
        call_state=call_state,
    )
```

**Step 4: Run tests**

Run: `python -m pytest tests/webhook/test_unitalk_handler.py -v`
Expected: ALL PASS

**Step 5: Commit**

```
fix: handle store_result failure in webhook, always return 200
```

---

## Task 5: Bug 6 — `consume_results()` no try/except in both getters

**Problem:** Both `batch_list_getter_impl` (line 71) and `contact_card_getter_impl` (line 71) call `result_store.consume_results()` without error handling. Redis down → getter crash → dialog won't render.

**Files:**
- Modify: `call_bot/features/trainee/dialog/windows/batch_list.py:70-71`
- Modify: `call_bot/features/trainee/dialog/windows/contact_card.py:70-71`
- Test: `tests/features/test_batch_list.py`
- Test: `tests/features/test_contact_card.py`

**Step 1: Write failing tests**

In `test_batch_list.py`:

```python
class TestBatchListGetterRedisFailure:
    """consume_results() raises -> getter falls back to empty dict, no crash."""

    @pytest.mark.asyncio
    async def test_consume_results_failure_falls_back_to_empty(self) -> None:
        result_store = AsyncMock()
        result_store.consume_results.side_effect = ConnectionError("Redis down")
        dialog_data: dict[str, Any] = {
            "batch": [
                {"contact_id": 10, "call_state": None},
                {"contact_id": 11, "call_state": "reached"},
            ],
            "last_contact_id": 11,
        }

        result = await batch_list_getter_impl(
            batch_service=AsyncMock(),
            manager_reader=AsyncMock(),
            manager=_make_manager(),
            dialog_data=dialog_data,
            result_store=result_store,
            telegram_id=111,
        )

        assert result["count"] == 2
        # Batch unchanged — no webhook merge happened
        assert dialog_data["batch"][0]["call_state"] is None
        assert dialog_data["batch"][1]["call_state"] == "reached"
```

In `test_contact_card.py`:

```python
class TestContactCardGetterRedisFailure:
    """consume_results() raises -> getter falls back to empty dict, no crash."""

    @pytest.mark.asyncio
    async def test_consume_results_failure_falls_back_to_empty(self) -> None:
        reader = AsyncMock()
        reader.get_by_id.return_value = _make_contact()
        result_store = AsyncMock()
        result_store.consume_results.side_effect = ConnectionError("Redis down")
        batch: list[BatchEntry] = [{"contact_id": 42, "call_state": None}]

        result = await contact_card_getter_impl(
            contact_id=42,
            reader=reader,
            batch=batch,
            result_store=result_store,
            telegram_id=111,
        )

        # Getter still works — falls back to empty results
        assert result["show_call"] is True
        assert result["contact_id"] == 42
```

**Step 2: Run tests to verify they fail**

Run: `python -m pytest tests/features/test_batch_list.py::TestBatchListGetterRedisFailure -v`
Run: `python -m pytest tests/features/test_contact_card.py::TestContactCardGetterRedisFailure -v`
Expected: FAIL — `ConnectionError` propagates

**Step 3: Fix both getters**

In `batch_list.py`, add `import structlog` at top and logger initialization:
```python
import structlog

logger = structlog.get_logger(__name__)
```

Replace line 71:
```python
    # Merge pending webhook results
    try:
        results = await result_store.consume_results(telegram_id)
    except Exception:
        logger.warning("consume_results_failed", telegram_id=telegram_id)
        results = {}
```

In `contact_card.py`, replace line 71:
```python
    # Merge pending webhook results
    try:
        results = await result_store.consume_results(telegram_id)
    except Exception:
        logger.warning("consume_results_failed", telegram_id=telegram_id)
        results = {}
```

**Step 4: Run tests**

Run: `python -m pytest tests/features/test_batch_list.py tests/features/test_contact_card.py -v`
Expected: ALL PASS

**Step 5: Commit**

```
fix: graceful degradation for consume_results Redis failure in both getters
```

---

## Task 6: Gap 1 — `on_call_impl` business errors not logged

**Problem:** `SipNotFoundError`, `SipNotReadyError`, `WrongPhoneError` are caught in `on_call_impl` (lines 228-233) and returned as user text, but NOT logged. Per "log OR raise" rule — they're handled here, so they must be logged at the handling site.

**Files:**
- Modify: `call_bot/features/trainee/dialog/windows/contact_card.py:218-238`
- Test: `tests/features/test_contact_card.py`

**Step 1: Write tests**

```python
class TestOnCallImplLogging:
    """Business errors must be logged when handled (log OR raise rule)."""

    @pytest.mark.asyncio
    async def test_sip_not_found_logs_warning(self) -> None:
        initiator = AsyncMock(spec=CallInitiator)
        initiator.direct_call.side_effect = SipNotFoundError(sip="10001")
        with patch(
            "call_bot.features.trainee.dialog.windows.contact_card.logger"
        ) as mock_logger:
            await on_call_impl(
                sip_line="10001",
                phone="+998901234567",
                contact_id=42,
                telegram_id=111,
                call_initiator=initiator,
            )
            mock_logger.warning.assert_called_once()
            call_kwargs = mock_logger.warning.call_args
            assert call_kwargs[0][0] == "call_error"
            assert call_kwargs[1]["contact_id"] == 42

    @pytest.mark.asyncio
    async def test_sip_not_ready_logs_warning(self) -> None:
        initiator = AsyncMock(spec=CallInitiator)
        initiator.direct_call.side_effect = SipNotReadyError(sip="10001")
        with patch(
            "call_bot.features.trainee.dialog.windows.contact_card.logger"
        ) as mock_logger:
            await on_call_impl(
                sip_line="10001",
                phone="+998901234567",
                contact_id=42,
                telegram_id=111,
                call_initiator=initiator,
            )
            mock_logger.warning.assert_called_once()

    @pytest.mark.asyncio
    async def test_wrong_phone_logs_warning(self) -> None:
        initiator = AsyncMock(spec=CallInitiator)
        initiator.direct_call.side_effect = WrongPhoneError(phone="+invalid")
        with patch(
            "call_bot.features.trainee.dialog.windows.contact_card.logger"
        ) as mock_logger:
            await on_call_impl(
                sip_line="10001",
                phone="+invalid",
                contact_id=42,
                telegram_id=111,
                call_initiator=initiator,
            )
            mock_logger.warning.assert_called_once()

    @pytest.mark.asyncio
    async def test_no_sip_line_logs_warning(self) -> None:
        initiator = AsyncMock(spec=CallInitiator)
        with patch(
            "call_bot.features.trainee.dialog.windows.contact_card.logger"
        ) as mock_logger:
            await on_call_impl(
                sip_line=None,
                phone="+998901234567",
                contact_id=42,
                telegram_id=111,
                call_initiator=initiator,
            )
            mock_logger.warning.assert_called_once()
```

Add import: `from unittest.mock import AsyncMock, patch`

**Step 2: Run tests to verify they fail**

Run: `python -m pytest tests/features/test_contact_card.py::TestOnCallImplLogging -v`
Expected: FAIL — `mock_logger.warning.assert_called_once()` fails (no logging calls)

**Step 3: Fix — add logging to each handled error**

Replace `on_call_impl` body (lines 218-238):

```python
async def on_call_impl(
    *,
    sip_line: str | None,
    phone: str,
    contact_id: int,
    telegram_id: int,
    call_initiator: CallInitiator,
) -> str | None:
    """Initiate call via Unitalk API.

    Returns error message string on failure, None on success.
    """
    if sip_line is None:
        logger.warning("call_error", contact_id=contact_id, reason="no_sip_line")
        return ManagerTemplates.call_error_no_sip()

    try:
        await call_initiator.direct_call(
            sip=sip_line,
            number=phone,
            meta=f"{contact_id}:{telegram_id}",
        )
    except SipNotFoundError:
        logger.warning("call_error", contact_id=contact_id, sip=sip_line, reason="sip_not_found")
        return ManagerTemplates.call_error_no_sip()
    except SipNotReadyError:
        logger.warning("call_error", contact_id=contact_id, sip=sip_line, reason="sip_not_ready")
        return ManagerTemplates.call_error_sip_busy()
    except WrongPhoneError:
        logger.warning("call_error", contact_id=contact_id, reason="wrong_phone")
        return ManagerTemplates.call_error_wrong_phone()
    except UnitalkError as exc:
        logger.warning("unitalk_call_failed", contact_id=contact_id, error=str(exc))
        return ManagerTemplates.call_error_generic()

    return None
```

**Step 4: Run tests**

Run: `python -m pytest tests/features/test_contact_card.py -v`
Expected: ALL PASS

**Step 5: Commit**

```
fix: log business errors in on_call_impl (log OR raise rule)
```

---

## Task 7: Gap 2 + Section D — Unitalk service + webhook full logging

**Problem:**
- `unitalk_service.py`: `_handle_api_error` raises WITHOUT logging response body. Success only logs `sip` and `meta`, not response. 5xx raises without logging.
- `webhook/unitalk.py`: No log on webhook received. No log of parsed CALL_END data.

**Files:**
- Modify: `call_bot/services/unitalk_service.py`
- Modify: `call_bot/webhook/unitalk.py`
- Modify: `call_bot/services/webhook_result_store.py`
- Test: `tests/services/test_unitalk_service.py` (new)
- Test: `tests/webhook/test_unitalk_handler.py`

### Step 1: Add logging to `unitalk_service.py`

Replace `_handle_api_error` and `direct_call` method:

```python
def _handle_api_error(
    response: httpx.Response,
    *,
    sip: str,
    number: str,
) -> None:
    """Map Unitalk error response to domain exception."""
    data: dict[str, Any] = response.json()
    message = data.get("message", "")

    logger.warning(
        "unitalk_error_response",
        status=response.status_code,
        body=data,
        sip=sip,
    )

    if message == "Sip not found":
        raise SipNotFoundError(sip=sip)
    if message == "Sip not ready":
        raise SipNotReadyError(sip=sip)
    if message == "Wrong phone":
        raise WrongPhoneError(phone=number)

    raise UnitalkError(message or f"Unitalk API error: {response.status_code}")
```

In `direct_call`, add logging for request, 5xx, and success:

```python
    async def direct_call(
        self,
        *,
        sip: str,
        number: str,
        meta: str,
    ) -> None:
        """...(docstring unchanged)..."""
        logger.info("unitalk_request", sip=sip, meta=meta)

        response = await self._client.post(
            f"{self._api_url}/phones/directCall",
            params={"sip": sip, "number": number, "meta": meta},
            headers={"Authorization": self._api_token},
        )

        if response.status_code >= 500:
            logger.warning(
                "unitalk_server_error",
                status=response.status_code,
                body=response.text,
                sip=sip,
            )
            response.raise_for_status()

        if response.status_code >= 400:
            _handle_api_error(response, sip=sip, number=number)

        logger.info(
            "unitalk_response",
            status=response.status_code,
            sip=sip,
            meta=meta,
        )
```

### Step 2: Add logging to `webhook/unitalk.py`

Add log statements at key points in `handle_call_end`:

After parsing JSON (after line 33, the event check):
```python
    logger.info("webhook_received", event=raw.get("event"))
```

After `CALL_END` parsing, before store_result (after line 54):
```python
    logger.info(
        "webhook_call_end",
        contact_id=contact_id,
        telegram_id=telegram_id,
        unitalk_state=payload.call.state,
        seconds_talk=payload.call.seconds_talk,
        meta=payload.call.meta,
    )
```

### Step 3: Add logging to `webhook_result_store.py`

Add structlog import and logger:

```python
import structlog

logger = structlog.get_logger(__name__)
```

In `store_result`, after `await pipe.execute()`:
```python
        logger.info(
            "result_stored",
            telegram_id=telegram_id,
            contact_id=contact_id,
            call_state=call_state,
        )
```

In `consume_results`, after `await self._redis.delete(key)`:
```python
        logger.info("results_consumed", telegram_id=telegram_id, count=len(raw))
```

### Step 4: Run all tests

Run: `python -m pytest tests/webhook/ tests/services/ -v`
Expected: ALL PASS (logging is additive, doesn't break behavior)

### Step 5: Commit

```
feat: add structured logging to unitalk service, webhook handler, and result store
```

---

## Task 8: Section C — Structured logging in trainee modules

**Problem:** No logging in `batch_list.py`, `contact_card.py` (beyond existing `unitalk_call_failed`), or `start.py`. Cannot debug what happens during trainee interactions.

**Files:**
- Modify: `call_bot/features/trainee/dialog/windows/batch_list.py`
- Modify: `call_bot/features/trainee/dialog/windows/contact_card.py`
- Modify: `call_bot/features/trainee/handlers/start.py`

### Step 1: Add logging to `batch_list.py`

Logger already added in Task 5. Add business event logs:

In `batch_list_getter_impl`, after first-load batch creation (after line 66):
```python
        logger.info(
            "batch_loaded",
            telegram_id=telegram_id,
            batch_size=len(contacts),
            start_id=start_id,
            last_contact_id=contacts[-1].id,
        )
```

In `batch_list_getter` wrapper, after FSM restore succeeds (after line 123):
```python
            logger.info("batch_restored_from_fsm", telegram_id=telegram_id)
```

Note: `telegram_id` is available as `dialog_manager.event.from_user.id` in the wrapper. Define `telegram_id` variable before the FSM restore block to reuse:
```python
    telegram_id: int = dialog_manager.event.from_user.id  # type: ignore[union-attr]
```
Then use `telegram_id` in the `batch_list_getter_impl` call and the log.

In `on_new_batch`, after successful batch fetch:
```python
    logger.info(
        "new_batch_loaded",
        batch_size=len(contacts),
        last_contact_id=contacts[-1].id,
    )
```

### Step 2: Add logging to `contact_card.py`

In `contact_card_getter_impl`, after determining card state (before each return), add a single log at the end. Better approach — add one log call before returning from the function. Restructure to log the state transition:

After the state determination logic, just before `return` in `contact_card_getter` wrapper (after line 183):
```python
    logger.info(
        "contact_card_rendered",
        contact_id=contact_id,
        has_result=result.get("has_result"),
        is_calling=result.get("is_calling"),
        show_manual=result.get("show_manual"),
        show_call=result.get("show_call"),
    )
```

In `on_call` wrapper, after successful call initiation (after line 277):
```python
    logger.info("call_initiated_by_trainee", contact_id=contact_id, telegram_id=callback.from_user.id)
```

In `_record_result`, log the result recording:
```python
    logger.info("result_recorded", contact_id=contact_id, call_state=call_state)
```

### Step 3: Add logging to `start.py`

Add structlog import and logger:
```python
import structlog

logger = structlog.get_logger(__name__)
```

In `cmd_start`, after the call protection guard block (after line 43):
```python
            logger.info("start_blocked_active_call", telegram_id=message.from_user.id, elapsed=elapsed)
```

After successful dialog start (after line 59):
```python
        logger.info("start_dialog_launched", telegram_id=message.from_user.id)
```

After clearing stale call (after line 45):
```python
            logger.info("stale_call_cleared", telegram_id=message.from_user.id, elapsed=elapsed)
```

After saving batch to FSM (after line 57):
```python
                logger.info("batch_saved_to_fsm", telegram_id=message.from_user.id)
```

### Step 4: Run all tests

Run: `python -m pytest tests/ -v`
Expected: ALL PASS

### Step 5: Commit

```
feat: add structured logging to trainee batch_list, contact_card, and start handler
```

---

## Task 9: Test coverage gaps — scenario and unit tests

**Problem:** Multiple test gaps identified during Phase 26 review. These tests would have caught the bugs earlier.

**Files:**
- Modify: `tests/features/test_contact_card.py`
- Modify: `tests/features/test_batch_list.py`
- Modify: `tests/webhook/test_unitalk_handler.py`
- Modify: `tests/scenarios/test_manager_flow.py`

### Step 1: Add scenario test — ContactNotFoundError during card view

```python
# In test_manager_flow.py, new class:

class TestManagerEdgeCases:
    """Edge case scenarios — errors during normal flow."""

    @pytest.mark.asyncio
    async def test_contact_not_found_during_card_view(
        self,
        dp: Dispatcher,
        holder: MockHolder,
    ) -> None:
        """Contact deleted between batch load and card view -> fallback card."""
        from call_bot.errors import ContactNotFoundError

        contact = _make_contact(1, "+79001111111", "Anna")
        holder.batch_service.get_batch.return_value = [contact]
        holder.contact_reader.get_by_id.side_effect = ContactNotFoundError(contact_id=1)

        async with MockTelegramBot(dp) as bot:
            await bot.send_message("/start")
            await bot.click_button_by_text("Понятно")
            await bot.click_button_by_text("⬜ 1")

            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            # Should show "not found" text, not crash
            bot.assert_last_bot_message_has_button("К списку")
```

### Step 2: Add scenario test — New batch when exhausted

```python
    @pytest.mark.asyncio
    async def test_new_batch_exhausted_shows_alert(
        self,
        dp: Dispatcher,
        holder: MockHolder,
    ) -> None:
        """All processed -> 'New batch' -> BatchExhaustedError -> toast alert."""
        contact = _make_contact(1, "+79001111111", "Anna")

        holder.batch_service.get_batch.side_effect = [
            [contact],  # First batch
            BatchExhaustedError(),  # New batch attempt
        ]
        holder.contact_reader.get_by_id.return_value = contact

        # Webhook marks contact as reached
        call_count = 0

        async def _consume(telegram_id: int) -> dict[int, CallResult]:
            nonlocal call_count
            call_count += 1
            if call_count >= 3:
                return {1: CallResult(call_state="reached", seconds_talk=10)}
            return {}

        holder.result_store.consume_results.side_effect = _consume

        async with MockTelegramBot(dp) as bot:
            await bot.send_message("/start")
            await bot.click_button_by_text("Понятно")

            # Open contact and back to trigger webhook merge
            await bot.click_button_by_text("⬜ 1")
            await bot.click_button_by_text("К списку")

            # Click new batch — should get toast, not crash
            await bot.click_button_by_text("Новый список")

            answers = bot.get_callback_answers()
            assert any(a.data.get("show_alert") for a in answers)
```

### Step 3: Enhance existing test — Bug 1 assertion

In `test_contact_card.py`, `TestContactCardGetterInitialState.test_contact_not_found_returns_fallback` (line 121), add after line 143:

```python
        assert "result_text" in result
```

### Step 4: Run all tests

Run: `python -m pytest tests/ -v`
Expected: ALL PASS

### Step 5: Commit

```
test: add missing scenario tests for ContactNotFound, BatchExhausted edge cases
```

---

## Task 10: Post-work command sequence

Run the full cycle as specified in CLAUDE.md:

1. `/lint` — ruff + mypy + PyCharm diagnostics, fix all issues
2. `/test` — run all tests, fix failures
3. `/test-quality` — hypothesis + mutmut, verify test quality
4. `/audit` — audit: complexity, dead code, security, typing, error handling
5. `/commit` — final commit with all fixes
6. `/progress` — update PROGRESS.md
