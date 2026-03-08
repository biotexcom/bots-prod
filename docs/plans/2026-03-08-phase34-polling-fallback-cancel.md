# Phase 34: Webhook Polling Fallback + Cancel Button

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Add polling fallback for lost Unitalk webhooks + cancel button so trainee can unblock themselves.

**Architecture:** Background `while True` poller per call polls `api/history/get` every 20s. Result stored in Redis (same as webhook). Cancel button kills poller + clears state. Lazy restart in getter re-launches poller after bot restart.

**Tech Stack:** asyncio tasks, httpx, Redis, aiogram-dialog, Dishka DI, stamina retry, structlog

---

### Task 1: BgManagerFactory module-level getter/setter

**Files:**
- Create: `call_bot/common/bg.py`
- Modify: `main.py:54-64`
- Modify: `call_bot/webhook/server.py:15-31`

**Step 1: Create `common/bg.py`**

```python
"""Module-level BgManagerFactory accessor — set once at startup, read anywhere."""

from aiogram_dialog.api.protocols.manager import BgManagerFactory

_bg_factory: BgManagerFactory | None = None


def set_bg_factory(factory: BgManagerFactory) -> None:
    global _bg_factory  # noqa: PLW0603
    _bg_factory = factory


def get_bg_factory() -> BgManagerFactory:
    if _bg_factory is None:
        msg = "BgManagerFactory not set — call set_bg_factory() at startup"
        raise RuntimeError(msg)
    return _bg_factory
```

**Step 2: Update `main.py` — call `set_bg_factory()` after `setup_dialogs()`**

After line `bg_factory = setup_dialogs(dp)`, add:
```python
from call_bot.common.bg import set_bg_factory
set_bg_factory(bg_factory)
```

`create_webhook_app()` still receives `bg_factory` as param (aiohttp is separate process scope, no change needed).

**Step 3: Run lint**

Run: `ruff check call_bot/common/bg.py main.py`

**Step 4: Commit**

```
feat: add BgManagerFactory module-level accessor (common/bg.py)
```

---

### Task 2: HistoryCallEntry Pydantic model

**Files:**
- Modify: `call_bot/webhook/models.py`

**Step 1: Add `HistoryCallEntry` model**

Append to `call_bot/webhook/models.py`:

```python
class HistoryCallEntry(BaseModel):
    """Single call record from Unitalk api/history/get response."""

    model_config = ConfigDict(frozen=True, populate_by_name=True)

    id: int
    state: str | None = None
    meta: str | None = None
    to: list[str]
    seconds_full_time: int = Field(alias="secondsFullTime")
    seconds_talk: int = Field(alias="secondsTalk")
    date: str
```

**Step 2: Run lint**

Run: `ruff check call_bot/webhook/models.py`

**Step 3: Commit**

```
feat: add HistoryCallEntry Pydantic model for Unitalk history API
```

---

### Task 3: CallHistoryReader protocol + UnitalkService.get_call_history()

**Files:**
- Modify: `call_bot/services/protocols.py`
- Modify: `call_bot/services/unitalk_service.py`
- Modify: `call_bot/providers/unitalk.py`

**Step 1: Add `CallHistoryReader` protocol to `services/protocols.py`**

Add after existing imports in TYPE_CHECKING block:
```python
from call_bot.webhook.models import HistoryCallEntry
```

Add protocol:
```python
@runtime_checkable
class CallHistoryReader(Protocol):
    """Poller — read call history from Unitalk API."""

    async def get_call_history(
        self, *, phone: str, date_from: str, date_to: str
    ) -> list[HistoryCallEntry]: ...
```

**Step 2: Add `get_call_history()` to `UnitalkService`**

Add to `UnitalkService` class:

```python
@stamina.retry(
    on=(httpx.HTTPStatusError, httpx.ConnectError),
    attempts=3,
    timeout=30,
)
async def get_call_history(
    self,
    *,
    phone: str,
    date_from: str,
    date_to: str,
) -> list[HistoryCallEntry]:
    """Fetch call history from Unitalk API.

    Args:
        phone: Phone number to filter (E.164).
        date_from: "YYYY-MM-DD HH:MM:SS" lower bound.
        date_to: "YYYY-MM-DD HH:MM:SS" upper bound.

    Returns:
        List of HistoryCallEntry (may be empty).

    Raises:
        UnitalkError: Non-retryable API error.
        httpx.HTTPStatusError: 5xx after retries exhausted.
    """
    from call_bot.webhook.models import HistoryCallEntry

    logger.info("unitalk_history_request", date_from=date_from)

    response = await self._client.post(
        f"{self._api_url}/api/history/get",
        json={
            "dateFrom": date_from,
            "dateTo": date_to,
            "limit": 5,
            "exactPhone": [phone],
        },
        headers={"Authorization": self._api_token},
    )

    if response.status_code >= 500:
        logger.warning(
            "unitalk_history_server_error",
            status=response.status_code,
            body=response.text,
        )
        response.raise_for_status()

    if response.status_code >= 400:
        data = response.json()
        raise UnitalkError(
            data.get("message", f"History API error: {response.status_code}")
        )

    data = response.json()
    calls = data.get("calls", [])
    logger.info("unitalk_history_response", count=len(calls))
    return [HistoryCallEntry.model_validate(c) for c in calls]
```

**Step 3: Update `providers/unitalk.py` — add `CallHistoryReader` to AnyOf**

```python
from call_bot.services.protocols import CallHistoryReader, CallInitiator
# ...
) -> AnyOf[UnitalkService, CallInitiator, CallHistoryReader]:
```

**Step 4: Run lint**

Run: `ruff check call_bot/services/protocols.py call_bot/services/unitalk_service.py call_bot/providers/unitalk.py`

**Step 5: Commit**

```
feat: add CallHistoryReader protocol + UnitalkService.get_call_history()
```

---

### Task 4: CallPollerService + CallPollerEnsurer protocol

**Files:**
- Modify: `call_bot/services/protocols.py`
- Create: `call_bot/services/call_poller.py`
- Create: `call_bot/providers/call_poller.py`

**Step 1: Add `CallResultPoller` and `CallPollerEnsurer` protocols**

Add to `services/protocols.py`:

```python
@runtime_checkable
class CallResultPoller(Protocol):
    """Background poller — poll Unitalk history until result found."""

    async def poll_until_result(
        self,
        *,
        phone: str,
        contact_id: int,
        telegram_id: int,
        call_initiated_at: float,
    ) -> None: ...


@runtime_checkable
class CallPollerEnsurer(Protocol):
    """Getter — ensure polling is active for a contact."""

    def ensure_polling(
        self,
        *,
        contact_id: int,
        phone: str,
        telegram_id: int,
        call_initiated_at: float,
    ) -> None: ...
```

**Step 2: Create `call_bot/services/call_poller.py`**

```python
"""Background call result poller — polls Unitalk history as webhook fallback."""

import asyncio
from datetime import UTC, datetime, timedelta

import structlog
from aiogram import Bot

from call_bot.common.bg import get_bg_factory
from call_bot.config import Settings
from call_bot.services.protocols import CallHistoryReader, WebhookResultWriter

logger = structlog.get_logger(__name__)

_POLL_INTERVAL = 20  # seconds
_HISTORY_MARGIN = timedelta(minutes=1)

# Module-level poller registry: contact_id → Task
_active_pollers: dict[int, asyncio.Task[None]] = {}


def _log_task_exception(task: asyncio.Task[None]) -> None:
    """Done callback: log unhandled exceptions, remove from registry."""
    # Find and remove from registry
    for cid, t in list(_active_pollers.items()):
        if t is task:
            _active_pollers.pop(cid, None)
            break
    if not task.cancelled() and (exc := task.exception()):
        logger.exception("poller_task_failed", exc_info=exc)


class CallPollerService:
    """Polls Unitalk call history until final result found.

    Used as webhook fallback — if webhook doesn't arrive,
    poller finds the result and writes to Redis + triggers card redraw.
    """

    __slots__ = ("_bot", "_history", "_settings", "_store")

    def __init__(
        self,
        history: CallHistoryReader,
        store: WebhookResultWriter,
        settings: Settings,
        bot: Bot,
    ) -> None:
        self._history = history
        self._store = store
        self._settings = settings
        self._bot = bot

    async def poll_until_result(
        self,
        *,
        phone: str,
        contact_id: int,
        telegram_id: int,
        call_initiated_at: float,
    ) -> None:
        """Poll Unitalk history in a loop until final call result found.

        Exits when: result found, task cancelled, or webhook already delivered.
        Writes result to Redis and triggers dialog redraw via BgManagerFactory.
        """
        date_from = datetime.fromtimestamp(call_initiated_at, tz=UTC) - _HISTORY_MARGIN
        date_from_str = date_from.strftime("%Y-%m-%d %H:%M:%S")

        logger.info(
            "poll_started",
            contact_id=contact_id,
            telegram_id=telegram_id,
        )

        while True:
            await asyncio.sleep(_POLL_INTERVAL)

            date_to_str = datetime.now(tz=UTC).strftime("%Y-%m-%d %H:%M:%S")

            try:
                entries = await self._history.get_call_history(
                    phone=phone,
                    date_from=date_from_str,
                    date_to=date_to_str,
                )
            except Exception:
                logger.exception("poll_history_error", contact_id=contact_id)
                from call_bot.common.notify_error import notify_error_topic

                await notify_error_topic(
                    self._bot,
                    self._settings,
                    f"Poller history error: contact_id={contact_id}",
                )
                continue

            # Find matching call by meta "contact_id:telegram_id"
            expected_meta = f"{contact_id}:{telegram_id}"
            for entry in entries:
                if entry.meta != expected_meta:
                    continue

                # Check final status: state is not None AND seconds_full_time > 0
                if entry.state is None or entry.seconds_full_time <= 0:
                    logger.debug(
                        "poll_not_final",
                        contact_id=contact_id,
                        state=entry.state,
                        seconds_full_time=entry.seconds_full_time,
                    )
                    continue

                # Final result found
                logger.info(
                    "poll_result_found",
                    contact_id=contact_id,
                    unitalk_state=entry.state,
                    seconds_talk=entry.seconds_talk,
                )

                await self._store.store_result(
                    telegram_id=telegram_id,
                    contact_id=contact_id,
                    unitalk_state=entry.state,
                    seconds_talk=entry.seconds_talk,
                )

                # Trigger dialog redraw
                try:
                    bg = get_bg_factory().bg(
                        bot=self._bot,
                        user_id=telegram_id,
                        chat_id=telegram_id,
                    )
                    await bg.update({})
                except Exception:
                    logger.exception("poll_bg_update_failed", telegram_id=telegram_id)

                return

            logger.debug("poll_no_result", contact_id=contact_id)

    def ensure_polling(
        self,
        *,
        contact_id: int,
        phone: str,
        telegram_id: int,
        call_initiated_at: float,
    ) -> None:
        """Ensure a poller task is running for the given contact.

        Called by getter on every render. If poller already exists — noop.
        If not (first call or bot restart) — launches new poller task.
        """
        if contact_id in _active_pollers:
            return

        task = asyncio.create_task(
            self.poll_until_result(
                phone=phone,
                contact_id=contact_id,
                telegram_id=telegram_id,
                call_initiated_at=call_initiated_at,
            ),
            name=f"poller:{contact_id}",
        )
        task.add_done_callback(_log_task_exception)
        _active_pollers[contact_id] = task
        logger.info("poller_launched", contact_id=contact_id)


def cancel_poller(contact_id: int) -> bool:
    """Cancel active poller for contact. Returns True if cancelled."""
    task = _active_pollers.pop(contact_id, None)
    if task is not None and not task.done():
        task.cancel()
        logger.info("poller_cancelled", contact_id=contact_id)
        return True
    return False


def get_active_pollers() -> dict[int, asyncio.Task[None]]:
    """Return active pollers dict (for monitoring in Phase 35)."""
    return _active_pollers
```

**Step 3: Create `call_bot/providers/call_poller.py`**

```python
"""CallPoller DI provider — APP scope."""

from aiogram import Bot
from dishka import AnyOf, Provider, Scope, provide

from call_bot.config import Settings
from call_bot.services.call_poller import CallPollerService
from call_bot.services.protocols import (
    CallHistoryReader,
    CallPollerEnsurer,
    CallResultPoller,
    WebhookResultWriter,
)


class CallPollerProvider(Provider):
    """APP scope: CallPollerService for background polling."""

    @provide(scope=Scope.APP)
    def call_poller(
        self,
        history: CallHistoryReader,
        store: WebhookResultWriter,
        settings: Settings,
        bot: Bot,
    ) -> AnyOf[CallPollerService, CallResultPoller, CallPollerEnsurer]:
        return CallPollerService(
            history=history,
            store=store,
            settings=settings,
            bot=bot,
        )
```

**Step 4: Run lint**

Run: `ruff check call_bot/services/protocols.py call_bot/services/call_poller.py call_bot/providers/call_poller.py`

**Step 5: Commit**

```
feat: add CallPollerService with ensure_polling + cancel_poller
```

---

### Task 5: Cancel button template

**Files:**
- Modify: `call_bot/features/trainee/templates.py`

**Step 1: Add `btn_reset_waiting()` to `ManagerTemplates`**

Add after `btn_retry_call()`:

```python
@staticmethod
def btn_reset_waiting() -> str:
    return _t(
        ru="❗❗❗ Сбросить ожидание",
        uz="❗❗❗ Kutishni bekor qilish",
    )
```

**Step 2: Run lint**

Run: `ruff check call_bot/features/trainee/templates.py`

**Step 3: Commit**

```
feat: add btn_reset_waiting() template for cancel button
```

---

### Task 6: ContactCardData type update

**Files:**
- Modify: `call_bot/features/trainee/types.py`

**Step 1: Add `show_cancel` to `ContactCardData`**

```python
class ContactCardData(TypedDict):
    """Return type for contact_card_getter_impl."""

    contact_id: int
    phone: str
    name: str
    card_text: str
    has_result: bool
    show_call: bool
    show_retry: bool
    is_calling: bool
    show_back: bool
    show_cancel: bool  # NEW
    call_btn_text: str
    result_text: NotRequired[str]
    calling_text: NotRequired[str]
```

**Step 2: Commit**

```
feat: add show_cancel flag to ContactCardData
```

---

### Task 7: contact_card.py — integrate poller + cancel button

This is the main integration task. Changes to `contact_card.py`:

**Files:**
- Modify: `call_bot/features/trainee/dialog/windows/contact_card.py`
- Modify: `call_bot/features/trainee/dialog/__init__.py`

**Step 1: Update imports in `contact_card.py`**

Add to imports:
```python
from call_bot.services.call_poller import cancel_poller
from call_bot.services.protocols import (
    CallInitiator,
    CallPollerEnsurer,
    WebhookResultConsumer,
)
```

**Step 2: Update `contact_card_getter_impl` signature + logic**

Add `poller_ensurer: CallPollerEnsurer | None = None` param.

In CALLING state block (after `if call_initiated_at is not None:`), add before return:
```python
# Ensure poller is running (first call or lazy restart after bot restart)
if poller_ensurer is not None:
    poller_ensurer.ensure_polling(
        contact_id=contact_id,
        phone=contact.phone,
        telegram_id=telegram_id,
        call_initiated_at=call_initiated_at,
    )
```

Add `"show_cancel": True` to CALLING state return dict.
Add `"show_cancel": False` to ALL other return dicts (DONE, ERROR, INITIAL, contact_not_found).

**Step 3: Update `contact_card_getter` wrapper**

Add `poller_ensurer: FromDishka[CallPollerEnsurer]` param.
Pass to `contact_card_getter_impl(... poller_ensurer=poller_ensurer)`.

**Step 4: Update `_handle_call_attempt` — launch poller on success**

After the success block (after `await fsm_context.update_data(call_initiated_at=now)`), add:
```python
# Launch poller as webhook fallback
cancel_poller(contact_id)  # cancel stale poller if any
```

Add `poller_ensurer: CallPollerEnsurer` param to `_handle_call_attempt`.
After success, launch poller:
```python
poller_ensurer.ensure_polling(
    contact_id=contact_id,
    phone=phone,
    telegram_id=callback.from_user.id,
    call_initiated_at=now,
)
```

**Step 5: Update `on_call` and `on_retry` — pass poller_ensurer**

Add `poller_ensurer: FromDishka[CallPollerEnsurer]` to both handler signatures.
Pass to `_handle_call_attempt(... poller_ensurer=poller_ensurer)`.

**Step 6: Update `on_retry` — cancel old poller before retry**

In `on_retry`, after `on_retry_impl(batch=batch, contact_id=contact_id)`, add:
```python
cancel_poller(contact_id)
```

**Step 7: Add `on_cancel_call` handler**

```python
@inject
async def on_cancel_call(
    callback: CallbackQuery,
    _widget: Button,
    dialog_manager: DialogManager,
) -> None:
    """Cancel waiting for call result — return to initial state."""
    contact_id: int = dialog_manager.dialog_data["contact_id"]
    batch: list[BatchEntry] = dialog_manager.dialog_data["batch"]

    # Cancel poller
    cancel_poller(contact_id)

    # Clear call_initiated_at in batch entry
    for entry in batch:
        if entry["contact_id"] == contact_id:
            entry.pop("call_initiated_at", None)
            entry.pop("call_error", None)
            break

    # Clear call_initiated_at in FSM state
    fsm_context: FSMContext | None = dialog_manager.middleware_data.get("state")
    if fsm_context is not None:
        await fsm_context.update_data(call_initiated_at=None)

    logger.info("call_cancelled_by_trainee", contact_id=contact_id)
    await dialog_manager.switch_to(ManagerSG.contact_card)
```

**Step 8: Add CANCEL_BUTTON widget**

```python
CANCEL_BUTTON = Button(
    text=Const(ManagerTemplates.btn_reset_waiting()),
    id="cancel_call",
    on_click=on_cancel_call,
    when="show_cancel",
)
```

**Step 9: Update `dialog/__init__.py` — add CANCEL_BUTTON to window**

Import `CANCEL_BUTTON` from contact_card and add to contact_card Window:
```python
from call_bot.features.trainee.dialog.windows.contact_card import (
    BACK_BUTTON,
    CALL_BUTTON,
    CANCEL_BUTTON,
    RETRY_BUTTON,
    contact_card_getter,
)
```

In `create_dialog()`, add `CANCEL_BUTTON` to the contact_card Window (after calling_text Format, before CALL_BUTTON):
```python
Window(
    Format("{card_text}"),
    Format("\n{calling_text}", when="is_calling"),
    Format("\n{result_text}", when="has_result"),
    CANCEL_BUTTON,
    CALL_BUTTON,
    RETRY_BUTTON,
    BACK_BUTTON,
    getter=contact_card_getter,
    state=ManagerSG.contact_card,
),
```

**Step 10: Run lint**

Run: `ruff check call_bot/features/trainee/dialog/windows/contact_card.py call_bot/features/trainee/dialog/__init__.py`

**Step 11: Commit**

```
feat: integrate poller + cancel button into contact card
```

---

### Task 8: Tests — CallPollerService

**Files:**
- Create: `tests/services/test_call_poller.py`

**Step 1: Write tests**

```python
"""Unit tests for CallPollerService."""

import asyncio
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from call_bot.services.call_poller import (
    CallPollerService,
    _active_pollers,
    cancel_poller,
)
from call_bot.webhook.models import HistoryCallEntry


@pytest.fixture(autouse=True)
def _clean_pollers():
    """Clean up active pollers between tests."""
    _active_pollers.clear()
    yield
    # Cancel any leftover tasks
    for task in _active_pollers.values():
        task.cancel()
    _active_pollers.clear()


def _make_history_entry(
    *,
    state: str | None = "ANSWER",
    seconds_full_time: int = 30,
    seconds_talk: int = 20,
    meta: str = "1:100",
) -> HistoryCallEntry:
    return HistoryCallEntry.model_validate({
        "id": 1,
        "state": state,
        "meta": meta,
        "to": ["+998901234567"],
        "secondsFullTime": seconds_full_time,
        "secondsTalk": seconds_talk,
        "date": "2026-03-08 12:00:00",
    })


@pytest.fixture
def mock_deps():
    history = AsyncMock()
    store = AsyncMock()
    settings = MagicMock()
    settings.owner_group_id = None
    settings.error_topic_id = None
    bot = MagicMock()
    return history, store, settings, bot


@pytest.fixture
def poller(mock_deps):
    history, store, settings, bot = mock_deps
    return CallPollerService(
        history=history, store=store, settings=settings, bot=bot,
    )


@pytest.mark.asyncio
async def test_poll_finds_final_result(poller, mock_deps):
    """Poller finds ANSWER result and stores it."""
    history, store, settings, bot = mock_deps
    entry = _make_history_entry(state="ANSWER", seconds_full_time=30, seconds_talk=20)
    history.get_call_history.return_value = [entry]

    with patch("call_bot.services.call_poller.asyncio.sleep", new_callable=AsyncMock):
        with patch("call_bot.services.call_poller.get_bg_factory") as mock_bg:
            mock_bg.return_value.bg.return_value.update = AsyncMock()
            await poller.poll_until_result(
                phone="+998901234567",
                contact_id=1,
                telegram_id=100,
                call_initiated_at=1709900000.0,
            )

    store.store_result.assert_awaited_once_with(
        telegram_id=100,
        contact_id=1,
        unitalk_state="ANSWER",
        seconds_talk=20,
    )


@pytest.mark.asyncio
async def test_poll_skips_non_final(poller, mock_deps):
    """Poller skips ringing (state=None) and waits for final."""
    history, store, _, _ = mock_deps
    ringing = _make_history_entry(state=None, seconds_full_time=0)
    final = _make_history_entry(state="NOANSWER", seconds_full_time=15, seconds_talk=0)
    history.get_call_history.side_effect = [[ringing], [final]]

    with patch("call_bot.services.call_poller.asyncio.sleep", new_callable=AsyncMock):
        with patch("call_bot.services.call_poller.get_bg_factory") as mock_bg:
            mock_bg.return_value.bg.return_value.update = AsyncMock()
            await poller.poll_until_result(
                phone="+998901234567",
                contact_id=1,
                telegram_id=100,
                call_initiated_at=1709900000.0,
            )

    assert history.get_call_history.await_count == 2
    store.store_result.assert_awaited_once()


@pytest.mark.asyncio
async def test_poll_skips_wrong_meta(poller, mock_deps):
    """Poller ignores calls with different meta."""
    history, store, _, _ = mock_deps
    wrong_meta = _make_history_entry(meta="999:888")
    correct = _make_history_entry(meta="1:100")
    history.get_call_history.side_effect = [[wrong_meta], [correct]]

    with patch("call_bot.services.call_poller.asyncio.sleep", new_callable=AsyncMock):
        with patch("call_bot.services.call_poller.get_bg_factory") as mock_bg:
            mock_bg.return_value.bg.return_value.update = AsyncMock()
            await poller.poll_until_result(
                phone="+998901234567",
                contact_id=1,
                telegram_id=100,
                call_initiated_at=1709900000.0,
            )

    assert history.get_call_history.await_count == 2


def test_ensure_polling_launches_task(poller):
    """ensure_polling creates a new task."""
    poller.ensure_polling(
        contact_id=1, phone="+998", telegram_id=100, call_initiated_at=1.0,
    )
    assert 1 in _active_pollers
    _active_pollers[1].cancel()


def test_ensure_polling_noop_if_exists(poller):
    """ensure_polling does nothing if poller already running."""
    poller.ensure_polling(
        contact_id=1, phone="+998", telegram_id=100, call_initiated_at=1.0,
    )
    first_task = _active_pollers[1]
    poller.ensure_polling(
        contact_id=1, phone="+998", telegram_id=100, call_initiated_at=1.0,
    )
    assert _active_pollers[1] is first_task
    first_task.cancel()


def test_cancel_poller_removes_task(poller):
    """cancel_poller cancels and removes task."""
    poller.ensure_polling(
        contact_id=1, phone="+998", telegram_id=100, call_initiated_at=1.0,
    )
    assert cancel_poller(1) is True
    assert 1 not in _active_pollers


def test_cancel_poller_nonexistent():
    """cancel_poller returns False for unknown contact."""
    assert cancel_poller(999) is False
```

**Step 2: Run tests**

Run: `pytest tests/services/test_call_poller.py -v`

**Step 3: Commit**

```
test: add unit tests for CallPollerService
```

---

### Task 9: Tests — contact card getter `show_cancel` flag + `on_cancel_call`

**Files:**
- Modify: `tests/dialogs/test_contact_card_getter.py` (existing)
- Create: `tests/dialogs/test_cancel_call.py` (if not already testing on_cancel)

**Step 1: Update existing getter tests — add `show_cancel` assertions**

Every existing getter test MUST assert `show_cancel` value:
- INITIAL state: `show_cancel=False`
- CALLING state: `show_cancel=True`
- DONE states: `show_cancel=False`
- ERROR state: `show_cancel=False`
- contact_not_found: `show_cancel=False`

Also add `poller_ensurer` param (pass `None` for tests that don't need it, mock for CALLING state tests).

**Step 2: Add test for `on_cancel_call`**

```python
@pytest.mark.asyncio
async def test_on_cancel_call_clears_state():
    """on_cancel_call clears call_initiated_at and cancels poller."""
    batch: list[BatchEntry] = [
        {"contact_id": 1, "unitalk_state": None, "call_initiated_at": 123.0},
    ]

    with patch("call_bot.features.trainee.dialog.windows.contact_card.cancel_poller") as mock_cancel:
        # ... set up dialog_manager mock, FSMContext mock
        # call on_cancel_call
        pass

    mock_cancel.assert_called_once_with(1)
    assert "call_initiated_at" not in batch[0]
```

(Exact test shape depends on existing test patterns — adapt to match `tests/dialogs/` conventions.)

**Step 3: Add test for lazy restart in getter**

```python
@pytest.mark.asyncio
async def test_calling_state_ensures_polling():
    """Getter calls ensure_polling in CALLING state."""
    mock_ensurer = MagicMock()
    # ... setup batch with call_initiated_at set, no unitalk_state
    result = await contact_card_getter_impl(
        ...,
        poller_ensurer=mock_ensurer,
    )
    mock_ensurer.ensure_polling.assert_called_once()
    assert result["show_cancel"] is True
```

**Step 4: Run tests**

Run: `pytest tests/dialogs/ -v -k "contact_card"`

**Step 5: Commit**

```
test: add show_cancel + on_cancel_call + lazy restart tests
```

---

### Task 10: Update rules files

**Files:**
- Modify: `.claude/rules/project-structure.md` — add `common/bg.py`, `services/call_poller.py`, `providers/call_poller.py`
- Modify: `.claude/rules/handlers.md` — add poller task lifecycle note, `BgManagerFactory` via `common/bg.py`
- Modify: `.claude/rules/error-handling.md` — add polling fallback pattern

**Step 1: project-structure.md updates**

Add under `common/`:
```
  common/bg.py                     # BgManagerFactory module-level getter/setter
```

Add under `services/`:
```
    call_poller.py               # CallPollerService — background Unitalk history poller + ensure_polling + cancel_poller
```

Add under `providers/`:
```
    call_poller.py               # CallPollerProvider (APP: CallPollerService → CallResultPoller, CallPollerEnsurer)
```

**Step 2: handlers.md — add rule about poller lifecycle**

Add after BgManagerFactory rule (#18):
```
21. **Poller task lifecycle** — `CallPollerService.ensure_polling()` in getter (lazy restart), `cancel_poller()` in retry/cancel handlers. Module-level `_active_pollers: dict[int, Task]` in `services/call_poller.py`. `add_done_callback` removes from dict + logs exceptions
```

Update rule #18:
```
18. **BgManagerFactory** — `setup_dialogs(dp)` returns it. `set_bg_factory()` in `main.py` stores at module level (`common/bg.py`). `get_bg_factory()` used by poller service. Also stored in `app["bg_factory"]` for webhook aiohttp handler
```

**Step 3: error-handling.md — add polling pattern**

Add after rule #7:
```
### 8. Background poller error handling
Poller runs outside middleware scope (like webhook handler). Errors in `get_call_history()` → `notify_error_topic()` + `continue` (keep polling). Errors in `store_result()` → retried by `@stamina.retry`. `CancelledError` → re-raised cleanly (task ends). `bg.update()` errors → logged, not fatal (card redraws on next getter call)
```

**Step 4: Commit**

```
docs: update rules for Phase 34 (poller, bg_factory, cancel button)
```

---

### Task 11: Full cycle — /lint → /test → /test-quality → /audit → /commit → /progress

Run the mandatory post-work command sequence:

1. `/lint` — fix all ruff + mypy + PyCharm issues
2. `/test` — run all tests, fix failures
3. `/test-quality` — hypothesis + mutation analysis
4. `/audit` — complexity, dead code, security, typing
5. `/commit` — final commit
6. `/progress` — update PROGRESS.md
