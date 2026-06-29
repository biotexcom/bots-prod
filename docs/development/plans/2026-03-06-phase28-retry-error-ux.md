# Phase 28: Retry + Error UX + Error Notifications + Remove sip_line

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** 99.9% uptime: retry on all external calls, error text on card (not popups), error notifications to owner topic, remove per-manager sip_line in favor of global `SIP_LINE`.

**Architecture:** `@stamina.retry` on Redis (store/consume) and Supabase (all repo methods). SIP errors stored in batch entry -> getter renders error text on card. `TelegramErrorMiddleware` catches unhandled exceptions -> sends traceback to error topic. `sip_line` removed from Manager model, dialog_data, FSM -- replaced by `Settings.sip_line` injected via DI.

**Tech Stack:** stamina, structlog, httpx, redis.asyncio, supabase, aiogram, aiogram-dialog, dishka

---

## Task 1: Add `error_topic_id` to Settings + remove `sip_line` from Manager model and DB

**Files:**
- Modify: `call_bot/config.py:53` -- rename `trainee_sip_line` -> `sip_line`, add `error_topic_id`
- Modify: `call_bot/models/manager.py:24` -- delete `sip_line` field
- Modify: `call_bot/services/dev_load.py:24,58-59` -- remove `sip_line` from `ManagerSeed` and `seed_managers()`
- Modify: `main.py:65` -- remove `sip_line=` from ManagerSeed
- Create: `db/migrations/008_drop_sip_line.sql`
- Create: `supabase/migrations/20260306100000_drop_sip_line.sql`
- Modify: `tests/models/test_manager.py` -- delete `test_sip_line_defaults_to_none`, `test_sip_line_set`
- Modify: `tests/services/test_dev_load.py` -- delete `test_includes_sip_line_when_present`, `test_excludes_sip_line_when_none`, `test_sip_line_default_none`
- Modify: `tests/conftest.py:133-145` -- remove `sip_line` param from `make_manager` fixture
- Modify: `tests/repositories/test_manager_repo.py:71-85` -- delete `test_returns_sip_line`, `test_sip_line_defaults_to_none`

**Step 1: Update config.py**

`call_bot/config.py`:
```python
# Dev bootstrap (seed managers on startup)
owner_telegram_id: int | None = None
trainee_telegram_id: int | None = None

# SIP line for outbound calls (one global line)
sip_line: str | None = None

# Error notifications (separate topic for errors)
error_topic_id: int | None = None
```

`.env` and `.env.test` already have `SIP_LINE=10884` and `ERROR_TOPIC_ID=797`.

**Step 2: Write migration files**

`db/migrations/008_drop_sip_line.sql`:
```sql
ALTER TABLE public.managers DROP COLUMN IF EXISTS sip_line;
```

`supabase/migrations/20260306100000_drop_sip_line.sql`:
```sql
ALTER TABLE public.managers DROP COLUMN IF EXISTS sip_line;
```

**Step 3: Update Manager model**

`call_bot/models/manager.py` -- delete line 24 (`sip_line: str | None = None`).

**Step 4: Remove sip_line from ManagerSeed and main.py**

`call_bot/services/dev_load.py` -- remove `sip_line` from `ManagerSeed` dataclass:
```python
@dataclass(frozen=True, slots=True)
class ManagerSeed:
    """One manager to seed into DB."""
    telegram_id: int
    name: str
    role: str
```

In `seed_managers()`, remove lines 58-59 (the `if m.sip_line:` block).

`main.py:65` -- remove `sip_line=settings.trainee_sip_line` from ManagerSeed construction.

**Step 5: Delete sip_line tests, update make_manager**

- `tests/models/test_manager.py` -- delete `test_sip_line_defaults_to_none` and `test_sip_line_set`
- `tests/services/test_dev_load.py` -- delete `test_includes_sip_line_when_present`, `test_excludes_sip_line_when_none`, `test_sip_line_default_none`
- `tests/conftest.py` -- remove `sip_line` param from `make_manager()` factory and its usage
- `tests/repositories/test_manager_repo.py` -- delete `test_returns_sip_line`, `test_sip_line_defaults_to_none`
- Any test creating ManagerSeed with `sip_line=` -- remove the argument
- `tests/scenarios/test_topic_flow.py:55,64` -- remove `sip_line` from `_make_trainee`
- `tests/scenarios/test_manager_flow.py:50,370,487` -- remove `sip_line` from `_make_test_manager()` and all Manager() constructions
- `tests/features/topic/handlers/test_managers.py:59,69` -- remove `sip_line` from fixture
- `tests/features/topic/test_templates.py:147,155,167,180` -- remove `sip_line` from template calls

**Step 6: Run tests**

```bash
pytest --tb=short -q
```

Expected: all sip_line-related tests deleted, remaining tests pass. Config test may need update for renamed field.

**Step 7: Commit**

```bash
git add -A && git commit -m "refactor: remove sip_line from Manager, rename trainee_sip_line -> sip_line, add error_topic_id"
```

---

## Task 2: Remove `sip_line` from dialog_data/FSM, inject Settings, add Settings to _MockProvider

**Files:**
- Modify: `call_bot/features/trainee/dialog/windows/onboarding.py:27` -- delete `dialog_data["sip_line"]` line
- Modify: `call_bot/features/trainee/dialog/windows/batch_list.py:71,132,136` -- remove sip_line store/restore
- Modify: `call_bot/features/trainee/handlers/start.py:71` -- remove `saved_sip_line` from FSM persistence
- Modify: `call_bot/features/trainee/dialog/windows/contact_card.py:247-264` -- inject Settings, use `settings.sip_line`
- Modify: `call_bot/features/topic/templates.py:88-112` -- remove `sip_line` from template methods
- Modify: `call_bot/features/topic/handlers/trainee_list.py:58,120` -- remove `sip_line=` args
- Modify: `tests/scenarios/test_manager_flow.py` -- add Settings to MockHolder + _MockProvider, update all sip assertions
- Modify: `tests/features/test_onboarding.py:52-56` -- delete `test_persists_sip_line`
- Modify: `tests/features/test_batch_list.py:215,242` -- remove `sip_line` from expected dialog_data
- Modify: `tests/features/test_start.py:354,386,397` -- remove `saved_sip_line` from FSM assertions
- Modify: `tests/features/topic/test_templates.py` -- remove `sip_line` from template test calls

**Step 1: Remove sip_line from onboarding getter**

`call_bot/features/trainee/dialog/windows/onboarding.py`:
- Delete line 27 (`dialog_data["sip_line"] = manager.sip_line`)
- Update docstring (line 20) to remove "and sip_line" mention

**Step 2: Remove sip_line from batch_list**

`call_bot/features/trainee/dialog/windows/batch_list.py`:
- Line 71: delete `dialog_data["sip_line"] = manager.sip_line`
- Line 132: delete `dialog_manager.dialog_data["sip_line"] = fsm_data.get("saved_sip_line")`
- Line 136: delete `saved_sip_line=None,` from `update_data()`

**Step 3: Remove sip_line from start.py FSM persistence**

`call_bot/features/trainee/handlers/start.py`:
- Line 71: delete `saved_sip_line=dialog_manager.dialog_data.get("sip_line"),`

**Step 4: Inject Settings into on_call, pass sip_line**

`call_bot/features/trainee/dialog/windows/contact_card.py`:

Add import: `from call_bot.config import Settings`

Change `on_call()` signature:
```python
@inject
async def on_call(
    callback: CallbackQuery,
    _widget: Button,
    dialog_manager: DialogManager,
    call_initiator: FromDishka[CallInitiator],
    settings: FromDishka[Settings],
) -> None:
    """DI-wired on_click for call button."""
    contact_id: int = dialog_manager.dialog_data["contact_id"]
    phone: str = dialog_manager.dialog_data["phone"]

    error = await on_call_impl(
        sip_line=settings.sip_line,
        phone=phone,
        contact_id=contact_id,
        telegram_id=callback.from_user.id,
        call_initiator=call_initiator,
    )
```

Remove: `sip_line: str | None = dialog_manager.dialog_data.get("sip_line")` (old line 257).

**Step 5: Remove sip_line from topic templates and handlers**

`call_bot/features/topic/templates.py`:
- `manager_list_item()` -- remove `sip_line` param and SIP display line
- `manager_card()` -- remove `sip_line` param and SIP display line

`call_bot/features/topic/handlers/trainee_list.py`:
- Line 58: remove `sip_line=m.sip_line`
- Line 120: remove `sip_line=manager.sip_line`

**Step 6: Add Settings to MockHolder + _MockProvider in scenario tests**

`tests/scenarios/test_manager_flow.py`:

```python
from call_bot.config import Settings

class MockHolder:
    def __init__(self) -> None:
        # ... existing mocks ...
        self.settings = Settings(
            bot_token="test",
            supabase_url="http://test",
            supabase_key="test",
            sip_line="10884",
        )

class _MockProvider(Provider):
    # ... existing providers ...

    @provide(scope=Scope.APP)
    def settings(self) -> Settings:
        return self._holder.settings
```

Update `dp` fixture -- `make_async_container` needs APP-scoped provider separate from REQUEST:
```python
@pytest_asyncio.fixture
async def dp(holder: MockHolder) -> AsyncIterator[Dispatcher]:
    dp = create_dp(storage=MemoryStorage())
    setup_dialogs(dp)
    container = make_async_container(_MockProvider(holder))
    setup_dishka(container=container, router=dp, auto_inject=True)
    yield dp
    await container.close()
```

Update `test_call_button_initiates_call` assertion -- sip now comes from Settings:
```python
holder.call_initiator.direct_call.assert_called_once_with(
    sip="10884",  # was "10001" (from Manager.sip_line)
    number="+79001111111",
    meta=f"1:{DEFAULT_USER_ID}",
)
```

Update `test_call_with_no_sip_line` -- test Settings with `sip_line=None`:
```python
async def test_call_with_no_sip_line(self, dp: Dispatcher, holder: MockHolder) -> None:
    holder.settings = Settings(
        bot_token="test", supabase_url="http://test", supabase_key="test",
        sip_line=None,
    )
    # ... rest of test ...
    # After Phase 28 Task 5: assert error text on card instead of popup
```

**Step 7: Update remaining tests**

- `tests/features/test_onboarding.py` -- delete `test_persists_sip_line`
- `tests/features/test_batch_list.py` -- remove `"sip_line": "10001"` from expected dialog_data dicts
- `tests/features/test_start.py` -- remove `"saved_sip_line"` from FSM data assertions
- `tests/features/topic/test_templates.py` -- remove `sip_line` from all template test calls

**Step 8: Run tests**

```bash
pytest --tb=short -q
```

**Step 9: Commit**

```bash
git add -A && git commit -m "refactor: remove sip_line from dialog_data/FSM, inject Settings for SIP"
```

---

## Task 3: Redis retry (`@stamina.retry`)

**Files:**
- Modify: `call_bot/services/webhook_result_store.py:38,61` -- add `@stamina.retry` to both methods
- Modify: `tests/conftest.py` -- add `_real_stamina` fixture
- Create: `tests/services/test_retry_redis.py` -- retry-specific tests

**Step 1: Add `_real_stamina` fixture to root conftest**

`tests/conftest.py` -- add fixture that re-enables stamina for retry tests:
```python
@pytest.fixture
def _real_stamina() -> Iterator[None]:
    """Re-enable stamina retries for tests that verify retry behavior."""
    stamina.set_testing(active=False)
    yield
    stamina.set_testing(active=True)
```

**Step 2: Write failing tests**

`tests/services/test_retry_redis.py`:
```python
"""Tests that @stamina.retry works on Redis store/consume."""
import pytest
from unittest.mock import AsyncMock, MagicMock

from call_bot.services.webhook_result_store import WebhookResultStore


@pytest.mark.usefixtures("_real_stamina")
class TestRedisRetry:
    @pytest.mark.asyncio
    async def test_store_result_retries_on_connection_error(self) -> None:
        """store_result retries on ConnectionError, succeeds on 2nd attempt."""
        redis_mock = AsyncMock()
        store = WebhookResultStore(redis_mock)
        pipe = AsyncMock()
        pipe.hset = AsyncMock()
        pipe.expire = AsyncMock()
        pipe.execute = AsyncMock(side_effect=[ConnectionError("down"), None])
        pipe.__aenter__ = AsyncMock(return_value=pipe)
        pipe.__aexit__ = AsyncMock(return_value=False)
        redis_mock.pipeline = MagicMock(return_value=pipe)

        await store.store_result(
            telegram_id=111, contact_id=1, unitalk_state="ANSWER", seconds_talk=10
        )
        assert pipe.execute.call_count == 2

    @pytest.mark.asyncio
    async def test_consume_results_retries_on_timeout(self) -> None:
        """consume_results retries on TimeoutError, succeeds on 2nd attempt."""
        redis_mock = AsyncMock()
        store = WebhookResultStore(redis_mock)
        redis_mock.hgetall = AsyncMock(
            side_effect=[TimeoutError("timeout"), {}]
        )
        result = await store.consume_results(telegram_id=111)
        assert result == {}
        assert redis_mock.hgetall.call_count == 2
```

**Step 3: Run tests -- expect FAIL**

```bash
pytest tests/services/test_retry_redis.py -v
```

**Step 4: Add @stamina.retry to both methods**

`call_bot/services/webhook_result_store.py`:

```python
import stamina
```

On `store_result()`:
```python
@stamina.retry(on=(ConnectionError, TimeoutError), attempts=3, timeout=5)
async def store_result(self, ...) -> None:
```

On `consume_results()`:
```python
@stamina.retry(on=(ConnectionError, TimeoutError), attempts=3, timeout=5)
async def consume_results(self, telegram_id: int) -> dict[int, CallResult]:
```

**Step 5: Run tests -- expect PASS**

```bash
pytest tests/services/test_retry_redis.py -v
pytest tests/services/test_webhook_result_store.py -v  # existing tests still pass (stamina disabled)
```

**Step 6: Commit**

```bash
git add -A && git commit -m "feat: add @stamina.retry to Redis store_result/consume_results"
```

---

## Task 4: Supabase retry (`@stamina.retry` on repo methods)

**Files:**
- Modify: `call_bot/repositories/contact_repo.py` -- add `@stamina.retry` to all methods
- Modify: `call_bot/repositories/manager_repo.py` -- add `@stamina.retry` to all methods
- Create: `tests/repositories/test_retry_supabase.py` -- retry-specific tests

**Step 1: Write failing tests**

`tests/repositories/test_retry_supabase.py`:
```python
"""Tests that @stamina.retry is applied to Supabase repo methods."""
import httpx
import pytest
from unittest.mock import AsyncMock, MagicMock

from call_bot.repositories.contact_repo import ContactRepository
from call_bot.repositories.manager_repo import ManagerRepository


@pytest.mark.usefixtures("_real_stamina")
class TestContactRepoRetry:
    @pytest.mark.asyncio
    async def test_get_by_id_retries_on_connect_error(self) -> None:
        client = AsyncMock()
        repo = ContactRepository(client)
        table = MagicMock()
        client.schema.return_value.table.return_value = table

        select = MagicMock()
        table.select.return_value = select
        eq = MagicMock()
        select.eq.return_value = eq
        eq.execute = AsyncMock(
            side_effect=[
                httpx.ConnectError("down"),
                MagicMock(data=[{
                    "id": 1, "phone": "+7900", "name": None, "city": None,
                    "age": None, "height": None, "weight": None,
                    "children_count": None, "cesarean_count": None,
                    "blood_type": None,
                }]),
            ]
        )

        contact = await repo.get_by_id(1)
        assert contact.id == 1
        assert eq.execute.call_count == 2


@pytest.mark.usefixtures("_real_stamina")
class TestManagerRepoRetry:
    @pytest.mark.asyncio
    async def test_get_by_telegram_id_retries_on_timeout(self) -> None:
        client = AsyncMock()
        repo = ManagerRepository(client)
        table = MagicMock()
        client.table.return_value = table

        select = MagicMock()
        table.select.return_value = select
        eq1 = MagicMock()
        select.eq.return_value = eq1
        eq1.execute = AsyncMock(
            side_effect=[
                httpx.TimeoutException("timeout"),
                MagicMock(data=[{
                    "id": 1, "telegram_id": 111, "name": "A",
                    "real_name": None, "role": "trainee",
                    "is_active": True, "created_at": "2026-01-01T00:00:00Z",
                }]),
            ]
        )

        result = await repo.get_by_telegram_id(111)
        assert result is not None
        assert result.telegram_id == 111
        assert eq1.execute.call_count == 2
```

**Step 2: Run tests -- expect FAIL**

```bash
pytest tests/repositories/test_retry_supabase.py -v
```

**Step 3: Add @stamina.retry to contact_repo.py**

```python
import httpx
import stamina
```

Decorate every method:
```python
@stamina.retry(on=(httpx.ConnectError, httpx.TimeoutException), attempts=3, timeout=10)
```

Apply to: `get_by_id`, `get_batch_after`, `count_all`, `get_id_at_offset`, `get_existing_phones`, `bulk_insert`, `delete_all`.

**Step 4: Add @stamina.retry to manager_repo.py**

```python
import httpx
import stamina
```

Same decorator on all methods: `get_by_telegram_id`, `get_active_by_role`, `get_all`, `get_by_id`, `update_active`, `upsert`, `delete_by_telegram_ids`.

**Step 5: Run tests -- expect PASS**

```bash
pytest tests/repositories/test_retry_supabase.py -v
pytest --tb=short -q  # full suite
```

**Step 6: Commit**

```bash
git add -A && git commit -m "feat: add @stamina.retry to all Supabase repo methods"
```

---

## Task 5: SIP error UX -- error text on card instead of popup

**Files:**
- Modify: `call_bot/errors.py` -- add `CallError(StrEnum)`
- Modify: `call_bot/features/trainee/types.py` -- add `call_error: NotRequired[str]` to BatchEntry
- Modify: `call_bot/features/trainee/templates.py` -- update error templates per spec, add `call_error_text()` dict dispatch
- Modify: `call_bot/features/trainee/dialog/windows/contact_card.py` -- return `CallError` from `on_call_impl`, write to batch entry, `switch_to` for redraw, getter renders error
- Modify: `tests/features/test_contact_card.py` -- update existing tests, add error card tests
- Modify: `tests/scenarios/test_manager_flow.py` -- update error scenario tests (card text, not popup)

**Step 1: Add CallError enum**

`call_bot/errors.py` -- add at the end:
```python
from enum import StrEnum

class CallError(StrEnum):
    """SIP call error types for card display."""
    SIP_NOT_FOUND = "sip_not_found"
    SIP_BUSY = "sip_busy"
    WRONG_PHONE = "wrong_phone"
    API_DOWN = "api_down"
```

**Step 2: Add call_error to BatchEntry**

`call_bot/features/trainee/types.py`:
```python
class BatchEntry(TypedDict):
    contact_id: int
    unitalk_state: str | None
    seconds_talk: NotRequired[int]
    call_initiated_at: NotRequired[float]
    retry_count: NotRequired[int]
    call_error: NotRequired[str]  # CallError value for card display
```

**Step 3: Update error templates with dict dispatch**

`call_bot/features/trainee/templates.py` -- replace the 4 error methods with new texts per spec:
```python
@staticmethod
def call_error_no_sip() -> str:
    return _t(
        ru="⚠️ Сервисная ошибка, починим скоро. Вернитесь через полчаса",
        uz="⚠️ Xizmat xatosi, tez orada tuzatamiz. Yarim soatdan keyin qayting",
    )

@staticmethod
def call_error_sip_busy() -> str:
    return _t(
        ru="⚠️ Линия занята, попробуйте через пару минут",
        uz="⚠️ Liniya band, bir necha daqiqadan so'ng urinib ko'ring",
    )

@staticmethod
def call_error_wrong_phone() -> str:
    return _t(
        ru="⚠️ Номер неверный, обзванивайте следующих",
        uz="⚠️ Raqam noto'g'ri, keyingilarni qo'ng'iroq qiling",
    )

@staticmethod
def call_error_generic() -> str:
    return _t(
        ru="⚠️ Проблемы с телефонией, попробуйте через полчаса",
        uz="⚠️ Telefoniya muammosi, yarim soatdan keyin urinib ko'ring",
    )
```

Add dict-based dispatcher (no lazy import -- follows `templates.md` rule "no logic in templates"):
```python
from collections.abc import Callable

# Module-level dict for call_error_text dispatch (after class definition)
_CALL_ERROR_MAP: dict[str, Callable[[], str]] = {
    "sip_not_found": ManagerTemplates.call_error_no_sip,
    "sip_busy": ManagerTemplates.call_error_sip_busy,
    "wrong_phone": ManagerTemplates.call_error_wrong_phone,
    "api_down": ManagerTemplates.call_error_generic,
}
```

Add static method on ManagerTemplates:
```python
@staticmethod
def call_error_text(error: str) -> str:
    """Map CallError value to display text."""
    return _CALL_ERROR_MAP.get(error, ManagerTemplates.call_error_generic)()
```

Note: `_CALL_ERROR_MAP` must be defined AFTER the class. Or use a method that references class methods by name.

**Step 4: Change on_call_impl return type**

`call_bot/features/trainee/dialog/windows/contact_card.py`:

```python
from call_bot.errors import CallError, ...

async def on_call_impl(
    *,
    sip_line: str | None,
    phone: str,
    contact_id: int,
    telegram_id: int,
    call_initiator: CallInitiator,
) -> CallError | None:
    """Initiate call. Returns CallError on failure, None on success."""
    if sip_line is None:
        logger.warning("call_error", contact_id=contact_id, reason="no_sip_line")
        return CallError.SIP_NOT_FOUND

    try:
        await call_initiator.direct_call(
            sip=sip_line,
            number=phone,
            meta=f"{contact_id}:{telegram_id}",
        )
    except SipNotFoundError:
        logger.warning("call_error", contact_id=contact_id, sip=sip_line, reason="sip_not_found")
        return CallError.SIP_NOT_FOUND
    except SipNotReadyError:
        logger.warning("call_error", contact_id=contact_id, sip=sip_line, reason="sip_not_ready")
        return CallError.SIP_BUSY
    except WrongPhoneError:
        logger.warning("call_error", contact_id=contact_id, reason="wrong_phone")
        return CallError.WRONG_PHONE
    except UnitalkError as exc:
        logger.warning("unitalk_call_failed", contact_id=contact_id, error=str(exc))
        return CallError.API_DOWN

    return None
```

**Step 5: Change on_call handler -- write error to batch entry + switch_to for redraw**

Key change: when `on_call_impl()` returns an error, we write it to batch entry and call `switch_to(ManagerSG.contact_card)` to force the getter to re-run and render error text on card.

Why `switch_to` is needed: `on_click` does NOT automatically re-run the getter. Without `switch_to`, the card stays frozen on the old state. The stager sees no change after pressing "Pozвонить" and thinks the bot is broken.

For the success path, `switch_to` is NOT needed -- the webhook will trigger `bg.update({})` which re-runs the getter.

```python
@inject
async def on_call(
    callback: CallbackQuery,
    _widget: Button,
    dialog_manager: DialogManager,
    call_initiator: FromDishka[CallInitiator],
    settings: FromDishka[Settings],
) -> None:
    """DI-wired on_click for call button."""
    contact_id: int = dialog_manager.dialog_data["contact_id"]
    phone: str = dialog_manager.dialog_data["phone"]

    error = await on_call_impl(
        sip_line=settings.sip_line,
        phone=phone,
        contact_id=contact_id,
        telegram_id=callback.from_user.id,
        call_initiator=call_initiator,
    )
    if error is not None:
        # Write error to batch entry
        batch: list[BatchEntry] = dialog_manager.dialog_data["batch"]
        for entry in batch:
            if entry["contact_id"] == contact_id:
                entry["call_error"] = error.value
                # WRONG_PHONE: mark as processed (shown as phone_icon in list)
                if error == CallError.WRONG_PHONE:
                    entry["unitalk_state"] = "WRONG_PHONE"
                break
        # Force getter re-run to render error text on card
        await dialog_manager.switch_to(ManagerSG.contact_card)
        return

    # Success -- store call_initiated_at in batch entry + FSM context
    now = time.time()
    batch: list[BatchEntry] = dialog_manager.dialog_data["batch"]
    for entry in batch:
        if entry["contact_id"] == contact_id:
            entry["call_initiated_at"] = now
            entry.pop("call_error", None)  # clear any previous error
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
```

**Step 6: Update getter to render error text on card**

In `contact_card_getter_impl()`, add `call_error` to the entry scan and a new ERROR state.

Update the entry scan (after line ~88):
```python
    call_error: str | None = None
    for entry in batch:
        if entry["contact_id"] == contact_id:
            unitalk_state = entry.get("unitalk_state")
            seconds_talk = entry.get("seconds_talk", 0)
            call_initiated_at = entry.get("call_initiated_at")
            retry_count = entry.get("retry_count", 0)
            call_error = entry.get("call_error")
            break
```

After the DONE states block (`if unitalk_state is not None:`), before the CALLING block, add ERROR state:
```python
    # ERROR state (SIP error written by on_call, no webhook result yet)
    if call_error is not None and unitalk_state is None:
        error_text = ManagerTemplates.call_error_text(call_error)
        show_call = call_error != "wrong_phone"
        return {
            "contact_id": contact.id,
            "phone": contact.phone,
            "name": contact.name or contact.phone,
            "card_text": card_text,
            "has_result": True,
            "result_text": error_text,
            "show_call": show_call,
            "show_retry": False,
            "is_calling": False,
            "show_back": True,
        }
```

Note: WRONG_PHONE has `unitalk_state="WRONG_PHONE"` set by `on_call()`, so it goes through the DONE path, not ERROR. The ERROR state handles SIP_NOT_FOUND, SIP_BUSY, API_DOWN where the call never went to Unitalk.

When stager clicks "Pozвонить" again on an error card, `on_call()` clears `call_error` on success path (`entry.pop("call_error", None)`), so the card returns to normal.

**Step 7: Write tests for error card display**

Add to `tests/features/test_contact_card.py`:
```python
class TestContactCardGetterErrorState:
    """Error text displayed on card instead of popup."""

    @pytest.mark.asyncio
    async def test_sip_not_found_shows_error_with_call_button(self) -> None:
        batch: list[BatchEntry] = [
            {"contact_id": 1, "unitalk_state": None, "call_error": "sip_not_found"}
        ]
        result = await contact_card_getter_impl(
            contact_id=1, reader=reader, batch=batch,
            result_store=mock_store, telegram_id=111,
        )
        assert result["has_result"] is True
        assert result["show_call"] is True  # can retry
        assert result["show_retry"] is False

    @pytest.mark.asyncio
    async def test_sip_busy_shows_error_with_call_button(self) -> None:
        batch: list[BatchEntry] = [
            {"contact_id": 1, "unitalk_state": None, "call_error": "sip_busy"}
        ]
        result = await contact_card_getter_impl(
            contact_id=1, reader=reader, batch=batch,
            result_store=mock_store, telegram_id=111,
        )
        assert result["has_result"] is True
        assert result["show_call"] is True

    @pytest.mark.asyncio
    async def test_api_down_shows_error_with_call_button(self) -> None:
        batch: list[BatchEntry] = [
            {"contact_id": 1, "unitalk_state": None, "call_error": "api_down"}
        ]
        result = await contact_card_getter_impl(
            contact_id=1, reader=reader, batch=batch,
            result_store=mock_store, telegram_id=111,
        )
        assert result["has_result"] is True
        assert result["show_call"] is True

    @pytest.mark.asyncio
    async def test_wrong_phone_goes_through_done_path(self) -> None:
        """WRONG_PHONE has unitalk_state set, so DONE path handles it."""
        batch: list[BatchEntry] = [
            {"contact_id": 1, "unitalk_state": "WRONG_PHONE", "call_error": "wrong_phone"}
        ]
        result = await contact_card_getter_impl(
            contact_id=1, reader=reader, batch=batch,
            result_store=mock_store, telegram_id=111,
        )
        assert result["has_result"] is True
        assert result["show_call"] is False
        assert result["show_retry"] is False
```

Update `on_call_impl` tests to assert `CallError` return:
```python
async def test_no_sip_line_returns_call_error(self) -> None:
    result = await on_call_impl(
        sip_line=None, phone="+7900", contact_id=1,
        telegram_id=111, call_initiator=mock_initiator,
    )
    assert result == CallError.SIP_NOT_FOUND

async def test_sip_not_found_returns_call_error(self) -> None:
    mock_initiator.direct_call.side_effect = SipNotFoundError(sip="10001")
    result = await on_call_impl(
        sip_line="10001", phone="+7900", contact_id=1,
        telegram_id=111, call_initiator=mock_initiator,
    )
    assert result == CallError.SIP_NOT_FOUND

async def test_wrong_phone_returns_call_error(self) -> None:
    mock_initiator.direct_call.side_effect = WrongPhoneError(phone="+7900")
    result = await on_call_impl(
        sip_line="10001", phone="+7900", contact_id=1,
        telegram_id=111, call_initiator=mock_initiator,
    )
    assert result == CallError.WRONG_PHONE

async def test_unitalk_error_returns_api_down(self) -> None:
    mock_initiator.direct_call.side_effect = UnitalkError("server error")
    result = await on_call_impl(
        sip_line="10001", phone="+7900", contact_id=1,
        telegram_id=111, call_initiator=mock_initiator,
    )
    assert result == CallError.API_DOWN
```

**Step 8: Update scenario tests -- card text instead of popup**

`tests/scenarios/test_manager_flow.py` -- update `TestManagerCallErrors`:

```python
async def test_call_with_no_sip_line(self, dp, holder) -> None:
    """Settings.sip_line=None -> error text on card, no popup."""
    holder.settings = Settings(
        bot_token="test", supabase_url="http://test", supabase_key="test",
        sip_line=None,
    )
    contact = _make_contact(1, "+79001111111", "Anna")
    holder.batch_service.get_batch.return_value = [contact]
    holder.contact_reader.get_by_id.return_value = contact

    async with MockTelegramBot(dp) as bot:
        await bot.send_message("/start")
        await bot.click_button_by_text("Понятно")
        await bot.click_button_by_text("⬜ 1")
        await bot.click_button_by_text("Позвонить")

        holder.call_initiator.direct_call.assert_not_called()

        # Error text on card, NOT popup
        last = bot.get_last_bot_message()
        assert "Сервисная ошибка" in last.text
        # Call button still visible for retry
        bot.assert_last_bot_message_has_button("Позвонить")
        bot.assert_last_bot_message_has_button("К списку")

async def test_call_sip_not_found_shows_card_error(self, dp, holder) -> None:
    contact = _make_contact(1, "+79001111111", "Anna")
    holder.batch_service.get_batch.return_value = [contact]
    holder.contact_reader.get_by_id.return_value = contact
    holder.call_initiator.direct_call.side_effect = SipNotFoundError(sip="10884")

    async with MockTelegramBot(dp) as bot:
        await bot.send_message("/start")
        await bot.click_button_by_text("Понятно")
        await bot.click_button_by_text("⬜ 1")
        await bot.click_button_by_text("Позвонить")

        last = bot.get_last_bot_message()
        assert "Сервисная ошибка" in last.text
        bot.assert_last_bot_message_has_button("Позвонить")

async def test_call_sip_busy_shows_card_error(self, dp, holder) -> None:
    contact = _make_contact(1, "+79001111111", "Anna")
    holder.batch_service.get_batch.return_value = [contact]
    holder.contact_reader.get_by_id.return_value = contact
    holder.call_initiator.direct_call.side_effect = SipNotReadyError(sip="10884")

    async with MockTelegramBot(dp) as bot:
        await bot.send_message("/start")
        await bot.click_button_by_text("Понятно")
        await bot.click_button_by_text("⬜ 1")
        await bot.click_button_by_text("Позвонить")

        last = bot.get_last_bot_message()
        assert "Линия занята" in last.text
        bot.assert_last_bot_message_has_button("Позвонить")

async def test_wrong_phone_no_call_button_and_processed(self, dp, holder) -> None:
    """WRONG_PHONE -> no call button, contact marked processed in list."""
    contact = _make_contact(1, "+79001111111", "Anna")
    holder.batch_service.get_batch.return_value = [contact]
    holder.contact_reader.get_by_id.return_value = contact
    holder.call_initiator.direct_call.side_effect = WrongPhoneError(phone="+79001111111")

    async with MockTelegramBot(dp) as bot:
        await bot.send_message("/start")
        await bot.click_button_by_text("Понятно")
        await bot.click_button_by_text("⬜ 1")
        await bot.click_button_by_text("Позвонить")

        last = bot.get_last_bot_message()
        assert "Не дозвонилась" in last.text  # WRONG_PHONE -> DONE path -> call_result_unknown()
        # No call button -- wrong phone can't be retried
        # Back button always visible
        bot.assert_last_bot_message_has_button("К списку")
```

Remove old tests that assert popup `callback_answers` for SIP errors.

**Step 9: Run tests**

```bash
pytest tests/features/test_contact_card.py -v
pytest tests/scenarios/test_manager_flow.py -v
pytest --tb=short -q
```

**Step 10: Commit**

```bash
git add -A && git commit -m "feat: SIP errors shown on card instead of popup, WRONG_PHONE marks processed"
```

---

## Task 6: Error notifications to error topic

**Files:**
- Modify: `call_bot/middleware/error_handler.py` -- add `except Exception` catch -> send to error topic
- Modify: `tests/middleware/test_error_handler.py` -- update existing test, add notification tests

**Step 1: Write failing tests**

`tests/middleware/test_error_handler.py` -- add new test class:
```python
from call_bot.config import Settings

class TestErrorNotification:
    """Unhandled exceptions send error message to error topic."""

    @pytest.mark.asyncio
    async def test_sends_to_error_topic(
        self, middleware: TelegramErrorMiddleware, event: AsyncMock,
    ) -> None:
        bot = AsyncMock()
        settings = Settings(
            bot_token="test", supabase_url="http://x", supabase_key="k",
            owner_group_id=-1001234, error_topic_id=797,
        )
        container = AsyncMock()
        container.get = AsyncMock(return_value=settings)
        data = {"event_from_user": MagicMock(id=111), "bot": bot, "dishka_container": container}

        handler = AsyncMock(side_effect=ValueError("something broke"))
        await middleware(handler, event, data)

        bot.send_message.assert_called_once()
        call_args = bot.send_message.call_args
        assert call_args.kwargs["chat_id"] == -1001234
        assert call_args.kwargs["message_thread_id"] == 797
        assert "ValueError" in call_args.kwargs["text"]
        assert "something broke" in call_args.kwargs["text"]

    @pytest.mark.asyncio
    async def test_no_error_topic_configured(
        self, middleware: TelegramErrorMiddleware, event: AsyncMock,
    ) -> None:
        bot = AsyncMock()
        settings = Settings(
            bot_token="test", supabase_url="http://x", supabase_key="k",
            owner_group_id=None, error_topic_id=None,
        )
        container = AsyncMock()
        container.get = AsyncMock(return_value=settings)
        data = {"event_from_user": MagicMock(id=111), "bot": bot, "dishka_container": container}

        handler = AsyncMock(side_effect=ValueError("broke"))
        await middleware(handler, event, data)

        bot.send_message.assert_not_called()

    @pytest.mark.asyncio
    async def test_notification_failure_does_not_crash(
        self, middleware: TelegramErrorMiddleware, event: AsyncMock,
    ) -> None:
        bot = AsyncMock()
        bot.send_message.side_effect = Exception("send failed")
        settings = Settings(
            bot_token="test", supabase_url="http://x", supabase_key="k",
            owner_group_id=-100, error_topic_id=1,
        )
        container = AsyncMock()
        container.get = AsyncMock(return_value=settings)
        data = {"event_from_user": MagicMock(id=111), "bot": bot, "dishka_container": container}

        handler = AsyncMock(side_effect=ValueError("original error"))
        # Should not raise -- notification failure is suppressed
        await middleware(handler, event, data)

    @pytest.mark.asyncio
    async def test_swallows_exception_for_user(
        self, middleware: TelegramErrorMiddleware, event: AsyncMock,
    ) -> None:
        """Unhandled exception is swallowed -- user sees no crash."""
        container = AsyncMock()
        container.get = AsyncMock(return_value=Settings(
            bot_token="t", supabase_url="http://x", supabase_key="k",
            owner_group_id=None,
        ))
        data = {"event_from_user": MagicMock(id=111), "bot": AsyncMock(), "dishka_container": container}

        handler = AsyncMock(side_effect=ValueError("unrelated"))
        # Does NOT raise -- middleware swallows
        result = await middleware(handler, event, data)
        assert result is None
```

Update existing test `test_propagates_non_telegram_errors` -- it now expects the error to be **swallowed**, not propagated:
```python
# DELETE this test -- replaced by TestErrorNotification.test_swallows_exception_for_user
```

**Step 2: Run tests -- expect FAIL**

```bash
pytest tests/middleware/test_error_handler.py -v
```

**Step 3: Implement error notification**

`call_bot/middleware/error_handler.py`:

```python
"""Telegram error handling middleware -- global error catch + error topic notification."""

import asyncio
import contextlib
import traceback
from collections.abc import Awaitable, Callable
from typing import Any

import structlog
from aiogram import BaseMiddleware, Bot
from aiogram.exceptions import (
    TelegramBadRequest,
    TelegramForbiddenError,
    TelegramRetryAfter,
)
from aiogram.types import TelegramObject

from call_bot.config import Settings

logger = structlog.get_logger(__name__)

_MAX_TB_FRAMES = 5
_MAX_MSG_LEN = 4000  # Telegram message limit is 4096


def _format_error_message(
    exc: Exception, user_id: int | None,
) -> str:
    """Format error for topic notification."""
    tb_lines = traceback.format_exception(type(exc), exc, exc.__traceback__)
    tb_text = "".join(tb_lines[-_MAX_TB_FRAMES:])

    parts = [
        "⚠️ Unhandled error",
        "",
        f"User: {user_id}",
        f"{type(exc).__name__}: {exc}",
        "",
        "Traceback:",
        tb_text,
    ]
    text = "\n".join(parts)
    return text[:_MAX_MSG_LEN]


class TelegramErrorMiddleware(BaseMiddleware):
    """Global middleware: Telegram API errors + unhandled exception notification.

    - TelegramRetryAfter: sleep + 1 retry, then re-raise.
    - TelegramBadRequest "message is not modified": swallow.
    - TelegramForbiddenError: log warning, swallow.
    - Any other Exception: log, send to error topic, swallow (user sees no crash).
    """

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        try:
            return await handler(event, data)
        except TelegramRetryAfter as e:
            logger.warning("telegram_retry_after", retry_after=e.retry_after)
            await asyncio.sleep(e.retry_after)
            try:
                return await handler(event, data)
            except TelegramRetryAfter:
                logger.error("telegram_retry_after_twice", retry_after=e.retry_after)
                raise
        except TelegramBadRequest as e:
            if "message is not modified" in str(e):
                logger.debug("telegram_message_not_modified")
                return None
            raise
        except TelegramForbiddenError:
            logger.warning("telegram_user_blocked_bot")
            return None
        except Exception as exc:
            user = data.get("event_from_user")
            user_id: int | None = user.id if user else None
            logger.exception("unhandled_error", user_id=user_id)
            await self._notify_error_topic(exc, user_id, data)
            return None

    async def _notify_error_topic(
        self,
        exc: Exception,
        user_id: int | None,
        data: dict[str, Any],
    ) -> None:
        """Send error summary to error topic. Never raises."""
        with contextlib.suppress(Exception):
            container = data.get("dishka_container")
            if container is None:
                return
            settings: Settings = await container.get(Settings)
            if settings.owner_group_id is None or settings.error_topic_id is None:
                return
            bot: Bot | None = data.get("bot")
            if bot is None:
                return

            text = _format_error_message(exc, user_id)
            await bot.send_message(
                chat_id=settings.owner_group_id,
                message_thread_id=settings.error_topic_id,
                text=text,
            )
```

**Step 4: Run tests -- expect PASS**

```bash
pytest tests/middleware/test_error_handler.py -v
pytest --tb=short -q
```

**Step 5: Commit**

```bash
git add -A && git commit -m "feat: unhandled exceptions sent to error topic with traceback"
```

---

## Task 7: Lint + full test suite + audit

**Step 1: /lint**

```bash
ruff check --fix . && ruff format .
mypy call_bot/ tests/
```

Fix any issues.

**Step 2: /test -- full suite**

```bash
pytest --tb=short -q
```

Fix any failures.

**Step 3: /test-quality -- hypothesis + mutmut**

Run on changed files.

**Step 4: /audit -- complexity, dead code, security, typing**

Audit changed modules.

**Step 5: Final commit**

```bash
git add -A && git commit -m "change Phase 28: retry + error UX + topic notifications + remove sip_line"
```

**Step 6: /progress -- update PROGRESS.md**

---

## Summary of changes

| Area | What changes |
|------|-------------|
| **Settings** | `trainee_sip_line` -> `sip_line`, new `error_topic_id: int \| None` |
| **Manager.sip_line** | Deleted from model, DB, seeds, dialog_data, FSM, topic templates |
| **Settings.sip_line** | Injected via `FromDishka[Settings]` into `on_call()` |
| **Redis retry** | `@stamina.retry(on=(ConnectionError, TimeoutError))` on store/consume |
| **Supabase retry** | `@stamina.retry(on=(httpx.ConnectError, httpx.TimeoutException))` on all repo methods |
| **SIP error UX** | `CallError(StrEnum)` -> stored in batch entry -> `switch_to` for redraw -> getter renders error text on card |
| **WRONG_PHONE** | Sets `unitalk_state="WRONG_PHONE"` -> contact marked processed |
| **Error notifications** | `TelegramErrorMiddleware` catches `except Exception` -> formatted traceback sent to `error_topic_id` topic |
| **DB migration** | `ALTER TABLE public.managers DROP COLUMN IF EXISTS sip_line` |
| **Test infra** | `_real_stamina` fixture, Settings in `_MockProvider`, card text assertions instead of popup |

## Fixes from code review (applied in this version)

1. **Settings in _MockProvider** -- APP-scoped provider with `sip_line="10884"` for scenario tests
2. **Scenario tests assert card text, not popup** -- replaced `callback_answers` checks with `last.text` assertions
3. **`sip="10884"` in direct_call assertion** -- from Settings, not Manager.sip_line
4. **`error_topic_id`** -- separate field in Settings (not reusing `owner_thread_id`)
5. **`except Exception` swallows** -- middleware no longer re-raises, `test_propagates_non_telegram_errors` replaced
6. **`switch_to(ManagerSG.contact_card)`** -- forces getter re-run after error (only for instant SIP errors, not webhook results)
7. **`_real_stamina` fixture** -- re-enables stamina for retry tests (global `stamina.set_testing(True)` disables by default)
8. **`_CALL_ERROR_MAP` dict dispatch** -- no lazy import in templates (follows templates.md rule), `from collections.abc import Callable` added
9. **WRONG_PHONE scenario test** -- asserts "Не дозвонилась" (DONE path via `call_result_unknown()`), not "Номер неверный"

## Rules to update after Phase 28
- `error-handling.md` -- add retry patterns (`@stamina.retry` on Redis, Supabase), SIP error UX (text on card, not popup), error topic notification
- `project-structure.md` -- remove `sip_line` from Manager, update Settings fields (`sip_line`, `error_topic_id`)
- `handlers.md` -- update SIP error handling (card text + `switch_to` instead of popup), `WRONG_PHONE` status
- `templates.md` -- new SIP error templates (card-based), `_CALL_ERROR_MAP` dict dispatch
- `middleware.md` -- add error notification to `TelegramErrorMiddleware` docs
- `development-plan.md` -- mark Phase 28 complete, remove draft
