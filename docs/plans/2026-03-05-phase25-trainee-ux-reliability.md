# Phase 25 — Trainee UX & Reliability

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Improve trainee UX (batch list, contact card call flow), fix middleware access bugs, add onboarding, protect /start during active calls.

**Architecture:** Six sub-tasks modifying trainee feature (dialog, middleware, handlers), topic feature (middleware, trainee_list), and adding a new `manager_activity` table with repo/provider. State machine for call flow lives in the dialog getter, driven by `call_initiated_at` (FSM context) and `call_state` (webhook result). Background 60s timer via `asyncio.create_task` + `_pending` tracking set.

**Tech Stack:** aiogram 3, aiogram-dialog, Dishka DI, Supabase (Postgres), Redis, structlog

---

## Task 1: ManagerAccessMiddleware — remove TTLCache, add CallbackQuery DB check (25.1)

**Files:**
- Modify: `call_bot/features/trainee/middleware/access.py`
- Test: `tests/features/trainee/middleware/test_access.py`

**Problem:** Line 49–50 skips all non-Message events — deactivated trainee can press inline buttons. TTLCache creates stale state: deactivated user stays denied for 24h even after reactivation; activated user stays allowed even after deactivation. Cache adds complexity without real benefit — `get_by_telegram_id` is a single indexed row lookup, fast enough for every request.

**Decision:** Remove `_denied` TTLCache entirely. Both `Message` and `CallbackQuery` do DB check every time. Denial response: `Message` → `event.answer(text)`, `CallbackQuery` → `callback.answer(text, show_alert=True)`.

**Step 1: Write failing tests**

```python
# tests/features/trainee/middleware/test_access.py

@pytest.mark.asyncio
async def test_callback_query_deactivated_shows_alert() -> None:
    """Deactivated trainee pressing button gets show_alert popup."""
    middleware = ManagerAccessMiddleware()

    deactivated = make_manager(is_active=False)
    reader = AsyncMock(spec=ManagerAuthChecker)
    reader.get_by_telegram_id.return_value = deactivated

    container = make_dishka_container(reader)
    callback = AsyncMock(spec=CallbackQuery)
    callback.from_user = MagicMock(id=deactivated.telegram_id)
    callback.message = MagicMock(spec=Message)
    callback.message.chat.type = ChatType.PRIVATE
    callback.answer = AsyncMock()

    handler = AsyncMock()
    result = await middleware(handler, callback, {"dishka_container": container})

    assert result is None
    handler.assert_not_called()
    callback.answer.assert_awaited_once()
    assert callback.answer.call_args.kwargs.get("show_alert") is True


@pytest.mark.asyncio
async def test_callback_query_unknown_user_shows_alert() -> None:
    """Unknown user pressing button gets show_alert popup."""
    middleware = ManagerAccessMiddleware()

    reader = AsyncMock(spec=ManagerAuthChecker)
    reader.get_by_telegram_id.return_value = None

    container = make_dishka_container(reader)
    callback = AsyncMock(spec=CallbackQuery)
    callback.from_user = MagicMock(id=99999)
    callback.message = MagicMock(spec=Message)
    callback.message.chat.type = ChatType.PRIVATE
    callback.answer = AsyncMock()

    handler = AsyncMock()
    result = await middleware(handler, callback, {"dishka_container": container})

    assert result is None
    handler.assert_not_called()
    callback.answer.assert_awaited_once()
    assert callback.answer.call_args.kwargs.get("show_alert") is True


@pytest.mark.asyncio
async def test_callback_query_active_trainee_passes_through() -> None:
    """Active trainee CallbackQuery passes through with data['trainee'] set."""
    middleware = ManagerAccessMiddleware()

    active = make_manager(is_active=True)
    reader = AsyncMock(spec=ManagerAuthChecker)
    reader.get_by_telegram_id.return_value = active

    container = make_dishka_container(reader)
    callback = AsyncMock(spec=CallbackQuery)
    callback.from_user = MagicMock(id=active.telegram_id)
    callback.message = MagicMock(spec=Message)
    callback.message.chat.type = ChatType.PRIVATE

    data: dict[str, Any] = {"dishka_container": container}
    handler = AsyncMock(return_value="ok")
    result = await middleware(handler, callback, data)

    assert result == "ok"
    assert data["trainee"] == active
    handler.assert_awaited_once()
```

**Step 2: Run tests to verify they fail**

Run: `pytest tests/features/trainee/middleware/test_access.py -v -k "callback_query"`
Expected: FAIL — current code passes CallbackQuery through without any checks.

**Step 3: Implement the fix**

Remove `cachetools` import and `_denied` cache. Unify Message + CallbackQuery handling:

```python
"""ManagerAccessMiddleware — DB-driven access control for private chat."""

from collections.abc import Awaitable, Callable
from typing import Any

import structlog
from aiogram import BaseMiddleware
from aiogram.enums import ChatType
from aiogram.types import CallbackQuery, Message, TelegramObject
from dishka import AsyncContainer
from dishka.integrations.aiogram import CONTAINER_NAME

from call_bot.features.trainee.templates import ManagerTemplates
from call_bot.repositories.protocols import ManagerAuthChecker

logger = structlog.get_logger(__name__)


class ManagerAccessMiddleware(BaseMiddleware):
    """Private chat access guard — DB check on every request."""

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        # Extract user_id from Message or CallbackQuery
        if isinstance(event, Message):
            if event.chat.type != ChatType.PRIVATE:
                return await handler(event, data)
            user = event.from_user
        elif isinstance(event, CallbackQuery):
            user = event.from_user
        else:
            return await handler(event, data)

        if user is None:
            return None

        # DB check
        container: AsyncContainer = data[CONTAINER_NAME]
        async with container() as request_container:
            reader = await request_container.get(ManagerAuthChecker)
            manager = await reader.get_by_telegram_id(user.id)

        if manager is None:
            await self._deny(event, ManagerTemplates.no_access(), user.id, "not_found")
            return None

        if not manager.is_active:
            await self._deny(event, ManagerTemplates.deactivated(), user.id, "deactivated")
            return None

        data["trainee"] = manager
        return await handler(event, data)

    @staticmethod
    async def _deny(
        event: Message | CallbackQuery, text: str, user_id: int, reason: str
    ) -> None:
        """Send denial: popup for CallbackQuery, text reply for Message."""
        if isinstance(event, CallbackQuery):
            await event.answer(text, show_alert=True)
        else:
            await event.answer(text)
        logger.info("access_denied", user_id=user_id, reason=reason)
```

**Step 4: Run tests to verify they pass**

Run: `pytest tests/features/trainee/middleware/test_access.py -v`
Expected: ALL PASS

**Step 5: Fix single middleware instance in `trainee/__init__.py`**

Current code creates two separate instances. After removing TTLCache middleware is stateless, but use one instance for cleanliness:

```python
# In setup() — replace lines 29-30
access_mw = ManagerAccessMiddleware()
router.message.outer_middleware(access_mw)
router.callback_query.outer_middleware(access_mw)
```

**Step 6: Run tests to verify they pass**

Run: `pytest tests/features/trainee/middleware/test_access.py -v`
Expected: ALL PASS

**Step 7: Commit**

```bash
git add call_bot/features/trainee/middleware/access.py call_bot/features/trainee/__init__.py tests/features/trainee/middleware/test_access.py
git commit -m "fix(trainee): remove TTLCache, add DB check for CallbackQuery in ManagerAccessMiddleware"
```

---

## Task 2: Middleware fixes — TopicAccessMiddleware trainee_list filter (25.1)

**Files:**
- Modify: `call_bot/features/topic/handlers/trainee_list.py:259`
- Test: `tests/features/topic/handlers/test_trainee_list.py`

**Problem:** `get_all()` returns all managers including Owner. Owner visible in list → can deactivate self → 24h lockout.

**Step 1: Write failing test**

```python
# In test file for trainee_list
@pytest.mark.asyncio
async def test_on_managers_filters_owner_from_list(
    # ... existing fixtures
) -> None:
    """Manager list should only show trainee role, not owner."""
    owner = make_manager(id=1, role=ManagerRole.OWNER, telegram_id=100)
    trainee = make_manager(id=2, role=ManagerRole.TRAINEE, telegram_id=200)
    manager_reader.get_all.return_value = [owner, trainee]

    # ... trigger on_managers handler ...

    # Verify owner is not in the displayed list
    # The text should contain trainee but not owner
```

**Step 2: Run test to verify it fails**

Expected: FAIL — current code shows all managers.

**Step 3: Implement the fix**

In `trainee_list.py`, line 259, change:
```python
# Before
managers = await manager_reader.get_all()

# After
all_managers = await manager_reader.get_all()
managers = [m for m in all_managers if m.role == ManagerRole.TRAINEE]
```

Also add import if not present: `from call_bot.models.enums import ManagerRole` (already imported via Manager model path — check).

Apply same fix in these handlers that also call `get_all()`:
- `on_manager_page` (line 283)
- `on_manager_deactivate` (line 359)
- `on_manager_activate` (line 384)

All four occurrences of `await manager_reader.get_all()` in the file need filtering.

**Step 4: Run tests**

Run: `pytest tests/features/topic/handlers/test_trainee_list.py -v`
Expected: ALL PASS

**Step 5: Commit**

```bash
git add call_bot/features/topic/handlers/trainee_list.py tests/features/topic/handlers/test_trainee_list.py
git commit -m "fix(topic): filter trainee_list to show only trainee role, hide owner"
```

---

## Task 3: Batch list UI — width=3 + progress header (25.2)

**Files:**
- Modify: `call_bot/features/trainee/dialog/windows/batch_list.py:141` (Select widget)
- Modify: `call_bot/features/trainee/dialog/windows/batch_list.py:90` (batch_header)
- Modify: `call_bot/features/trainee/templates.py:68` (batch_header method)
- Test: `tests/features/trainee/dialog/windows/test_batch_list.py`

**Step 1: Write failing tests**

```python
@pytest.mark.asyncio
async def test_batch_header_shows_progress(
    # fixtures
) -> None:
    """batch_header must show processed/total count."""
    batch = [
        BatchEntry(contact_id=1, call_state="reached"),
        BatchEntry(contact_id=2, call_state=None),
        BatchEntry(contact_id=3, call_state="not_reached"),
    ]
    dialog_data = {"batch": batch, "last_contact_id": 3, "sip_line": "100"}
    result = await batch_list_getter_impl(
        batch_service=mock_batch_service,
        manager_reader=mock_manager_reader,
        manager=mock_manager,
        dialog_data=dialog_data,
        result_store=mock_result_store,
        telegram_id=12345,
    )
    header = result["batch_header"]
    assert "2/3" in header  # 2 processed out of 3
```

**Step 2: Run test to verify it fails**

Expected: FAIL — current header shows only total count.

**Step 3: Implement changes**

3a. Update `ManagerTemplates.batch_header` in `templates.py`:
```python
@staticmethod
def batch_header(*, processed: int, total: int) -> str:
    return _t(
        ru=f"\U0001f4cb Контакты для обзвона ({processed}/{total} обработано):",
        uz=f"\U0001f4cb Qo'ng'iroq uchun kontaktlar ({processed}/{total} qayta ishlangan):",
    )
```

3b. Update getter in `batch_list.py` — compute `processed` count:
```python
processed = sum(1 for e in batch if e["call_state"] is not None)
# ...
"batch_header": ManagerTemplates.batch_header(processed=processed, total=len(items)),
```

3c. Add `width=3` to Select widget in `batch_list.py`:
```python
batch_list_select: Select[dict[str, object]] = Select(
    text=Format("{item[display]}"),
    id="contact_select",
    item_id_getter=lambda item: str(item["id"]),
    items="contacts",
    on_click=on_contact_selected,  # type: ignore[arg-type]
    width=3,
)
```

**Step 4: Run tests**

Run: `pytest tests/features/trainee/ -v`
Expected: ALL PASS

**Step 5: Commit**

```bash
git add call_bot/features/trainee/dialog/windows/batch_list.py call_bot/features/trainee/templates.py tests/
git commit -m "feat(trainee): batch list width=3, progress header (X/Y processed)"
```

---

## Task 4: Call flow state machine + contact not found (25.3 + 25.5)

Merges contact_not_found handling (25.5) into the full getter rewrite. The card getter determines state from dialog_data flags. States:
- **INITIAL**: no `call_initiated_at`, no `call_state` → buttons: Call + Back
- **CALLING**: `call_initiated_at` set, elapsed < 60s, no `call_state` → no buttons (locked)
- **MANUAL**: `call_initiated_at` set, elapsed >= 60s, no `call_state` → buttons: Reached + Not reached + Back
- **ERROR**: `call_error` set → same as INITIAL (retry allowed), toast was already shown
- **DONE**: `call_state` set → result text + Back only

**Files:**
- Modify: `call_bot/features/trainee/dialog/windows/contact_card.py` (getter + on_call + widgets)
- Modify: `call_bot/features/trainee/dialog/__init__.py` (update Window widgets)
- Modify: `call_bot/features/trainee/templates.py` (add calling_status, manual_prompt templates)
- Modify: `call_bot/features/trainee/types.py` (add call_initiated_at, call_error to BatchEntry or use dialog_data)
- Test: `tests/features/trainee/dialog/windows/test_contact_card.py`

### Sub-step 4.1: Update types and templates

**Step 1: Update templates**

Add to `templates.py`:
```python
@staticmethod
def contact_not_found() -> str:
    return _t(
        ru="Контакт удалён или не найден",
        uz="Kontakt o'chirilgan yoki topilmadi",
    )

@staticmethod
def calling_status(*, seconds_left: int) -> str:
    return _t(
        ru=f"📞 Звонок в процессе... ({seconds_left} сек)",
        uz=f"📞 Qo'ng'iroq davom etmoqda... ({seconds_left} sek)",
    )

@staticmethod
def manual_prompt() -> str:
    return _t(
        ru="⏰ Время ожидания истекло. Отметьте результат вручную:",
        uz="⏰ Kutish vaqti tugadi. Natijani qo'lda belgilang:",
    )
```

No changes to `types.py` — call state lives in `dialog_data` directly, not in `BatchEntry`.

**Step 2: Commit templates**

```bash
git add call_bot/features/trainee/templates.py
git commit -m "feat(trainee): add calling_status and manual_prompt templates"
```

### Sub-step 4.2: Rewrite contact card getter with state machine

**Step 1: Write failing tests for each state**

```python
import time

@pytest.mark.asyncio
async def test_contact_card_deleted_contact() -> None:
    """Deleted contact shows fallback text, hides all call buttons."""
    reader = AsyncMock(spec=ContactByIdReader)
    reader.get_by_id.side_effect = ContactNotFoundError(contact_id=42)
    result_store = AsyncMock(spec=WebhookResultConsumer)
    result_store.consume_results.return_value = {}

    result = await contact_card_getter_impl(
        contact_id=42,
        reader=reader,
        batch=[BatchEntry(contact_id=42, call_state=None)],
        result_store=result_store,
        telegram_id=12345,
        call_initiated_at=None,
    )
    assert result["has_result"] is True
    assert result["show_call"] is False
    assert result["show_manual"] is False
    assert result["show_back"] is True


@pytest.mark.asyncio
async def test_contact_card_initial_state() -> None:
    """No call_initiated_at, no call_state → INITIAL (show call+back buttons)."""
    result = await contact_card_getter_impl(
        contact_id=1,
        reader=mock_reader,
        batch=[BatchEntry(contact_id=1, call_state=None)],
        result_store=mock_store,
        telegram_id=123,
        call_initiated_at=None,
    )
    assert result["show_call"] is True
    assert result["show_manual"] is False
    assert result["show_back"] is True
    assert result["is_calling"] is False
    assert result["has_result"] is False


@pytest.mark.asyncio
async def test_contact_card_calling_state() -> None:
    """call_initiated_at set, elapsed < 60s → CALLING (no buttons)."""
    now = time.time()
    result = await contact_card_getter_impl(
        contact_id=1,
        reader=mock_reader,
        batch=[BatchEntry(contact_id=1, call_state=None)],
        result_store=mock_store,
        telegram_id=123,
        call_initiated_at=now,
    )
    assert result["is_calling"] is True
    assert result["show_call"] is False
    assert result["show_manual"] is False


@pytest.mark.asyncio
async def test_contact_card_manual_state() -> None:
    """call_initiated_at set, elapsed >= 60s → MANUAL (reached/not-reached buttons)."""
    old = time.time() - 65
    result = await contact_card_getter_impl(
        contact_id=1,
        reader=mock_reader,
        batch=[BatchEntry(contact_id=1, call_state=None)],
        result_store=mock_store,
        telegram_id=123,
        call_initiated_at=old,
    )
    assert result["show_manual"] is True
    assert result["show_call"] is False
    assert result["is_calling"] is False


@pytest.mark.asyncio
async def test_contact_card_done_state() -> None:
    """call_state set → DONE (result text + back only)."""
    result = await contact_card_getter_impl(
        contact_id=1,
        reader=mock_reader,
        batch=[BatchEntry(contact_id=1, call_state="reached", seconds_talk=45)],
        result_store=mock_store,
        telegram_id=123,
        call_initiated_at=None,
    )
    assert result["has_result"] is True
    assert result["show_call"] is False
    assert result["show_manual"] is False
```

**Step 2: Run tests to verify they fail**

Run: `pytest tests/features/trainee/dialog/windows/test_contact_card.py -v`
Expected: FAIL — getter doesn't accept `call_initiated_at` parameter.

**Step 3: Rewrite `contact_card_getter_impl`**

```python
import time

_CALL_TIMEOUT = 60  # seconds before manual result option

async def contact_card_getter_impl(
    *,
    contact_id: int,
    reader: ContactByIdReader,
    batch: list[BatchEntry],
    result_store: WebhookResultConsumer,
    telegram_id: int,
    call_initiated_at: float | None,  # Unix timestamp (time.time()), NOT monotonic
) -> dict[str, object]:
    """Load contact by id, merge webhook results, compute card state."""
    try:
        contact = await reader.get_by_id(contact_id)
    except ContactNotFoundError:
        return {
            "card_text": ManagerTemplates.contact_not_found(),
            "has_result": True,
            "no_result": False,
            "show_call": False,
            "show_manual": False,
            "show_back": True,
            "is_calling": False,
        }

    # Merge pending webhook results
    results = await result_store.consume_results(telegram_id)
    for entry in batch:
        cid = entry["contact_id"]
        if (r := results.get(cid)) is not None:
            entry["call_state"] = r.call_state
            entry["seconds_talk"] = r.seconds_talk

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

    # State machine: DONE > CALLING > MANUAL > INITIAL
    if call_state is not None:
        # DONE
        result_text = ManagerTemplates.call_result_text(
            call_state=call_state, seconds_talk=seconds_talk,
        )
        return {
            "card_text": card_text,
            "has_result": True,
            "no_result": False,
            "result_text": result_text,
            "show_call": False,
            "show_manual": False,
            "show_back": True,
            "is_calling": False,
        }

    if call_initiated_at is not None:
        elapsed = time.time() - call_initiated_at
        if elapsed < _CALL_TIMEOUT:
            # CALLING — locked, show countdown
            seconds_left = int(_CALL_TIMEOUT - elapsed)
            return {
                "card_text": card_text,
                "has_result": False,
                "no_result": False,
                "show_call": False,
                "show_manual": False,
                "show_back": False,
                "is_calling": True,
                "calling_status": ManagerTemplates.calling_status(seconds_left=seconds_left),
            }
        # MANUAL — timeout expired
        return {
            "card_text": card_text,
            "has_result": False,
            "no_result": False,
            "show_call": False,
            "show_manual": True,
            "show_back": True,
            "is_calling": False,
            "manual_prompt": ManagerTemplates.manual_prompt(),
        }

    # INITIAL — no call yet
    return {
        "card_text": card_text,
        "has_result": False,
        "no_result": True,
        "show_call": True,
        "show_manual": False,
        "show_back": True,
        "is_calling": False,
    }
```

**Step 4: Update the DI wrapper getter**

```python
@inject
async def contact_card_getter(
    dialog_manager: DialogManager,
    reader: FromDishka[ContactByIdReader],
    result_store: FromDishka[WebhookResultConsumer],
    **_kwargs: object,
) -> dict[str, object]:
    """DI-wired getter for aiogram-dialog Window."""
    contact_id: int = dialog_manager.dialog_data["contact_id"]
    batch: list[BatchEntry] = dialog_manager.dialog_data["batch"]
    call_initiated_at: float | None = dialog_manager.dialog_data.get("call_initiated_at")
    result = await contact_card_getter_impl(
        contact_id=contact_id,
        reader=reader,
        batch=batch,
        result_store=result_store,
        telegram_id=dialog_manager.event.from_user.id,  # type: ignore[union-attr]
        call_initiated_at=call_initiated_at,
    )
    if "phone" in result:
        dialog_manager.dialog_data["phone"] = result["phone"]
    return result
```

**Step 5: Run tests**

Run: `pytest tests/features/trainee/dialog/windows/test_contact_card.py -v`
Expected: ALL PASS

**Step 6: Commit**

```bash
git add call_bot/features/trainee/dialog/windows/contact_card.py tests/
git commit -m "feat(trainee): contact card state machine (INITIAL/CALLING/MANUAL/DONE)"
```

### Sub-step 4.3: Update on_call handler + background 60s timer

**Step 1: Write failing test**

```python
@pytest.mark.asyncio
async def test_on_call_sets_call_initiated_at() -> None:
    """Successful call sets call_initiated_at in dialog_data."""
    dialog_manager = MagicMock(spec=DialogManager)
    dialog_manager.dialog_data = {
        "contact_id": 1,
        "phone": "+123",
        "sip_line": "100",
    }
    call_initiator = AsyncMock(spec=CallInitiator)

    # ... call on_call_impl, then verify dialog_data has call_initiated_at
```

**Step 2: Implement on_call with timer**

Modify `on_call` in `contact_card.py`:

```python
import asyncio
import time

# Module-level task tracking (per async.md #1)
_pending: set[asyncio.Task[None]] = set()


@inject
async def on_call(
    callback: CallbackQuery,
    _widget: Button,
    dialog_manager: DialogManager,
    call_initiator: FromDishka[CallInitiator],
) -> None:
    """Initiate call, set timer, lock card."""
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
        # ERROR state — don't set call_initiated_at, allow retry
        await callback.answer(error, show_alert=True)
        return

    # Success — lock card
    dialog_manager.dialog_data["call_initiated_at"] = time.time()
    await callback.answer(ManagerTemplates.call_initiated())

    # Background redraw after 60s (async.md: track in _pending + add_done_callback)
    bg = dialog_manager.bg()
    task = asyncio.create_task(_delayed_redraw(bg, delay=_CALL_TIMEOUT))
    _pending.add(task)
    task.add_done_callback(_pending.discard)


async def _delayed_redraw(bg: Any, *, delay: int) -> None:
    """Sleep then trigger dialog redraw via BgManagerFactory."""
    await asyncio.sleep(delay)
    try:
        await bg.update({})
    except Exception:
        logger.warning("delayed_redraw_failed")
```

Note: `dialog_manager.bg()` returns a `BgManager` that can call `update({})` to redraw.

**Step 3: Run tests**

Run: `pytest tests/features/trainee/ -v`
Expected: ALL PASS

**Step 4: Commit**

```bash
git add call_bot/features/trainee/dialog/windows/contact_card.py tests/
git commit -m "feat(trainee): on_call sets timer, background redraw after 60s"
```

### Sub-step 4.4: Update dialog Window widgets for new states

**Step 1: Modify dialog `__init__.py`**

Update `create_dialog()` — the contact_card Window needs widgets that respond to new flags:

```python
from call_bot.features.trainee.dialog.windows.contact_card import (
    BACK_BUTTON,
    CALL_BUTTON,
    MANUAL_REACHED_BUTTON,
    MANUAL_NOT_REACHED_BUTTON,
    contact_card_getter,
)

def create_dialog() -> Dialog:
    return Dialog(
        Window(
            Format("{batch_header}", when="contacts"),
            Format("{batch_empty}", when="is_empty"),
            batch_list_select,
            NEW_BATCH_BUTTON,
            getter=batch_list_getter,
            state=ManagerSG.batch_list,
        ),
        Window(
            Format("{card_text}"),
            Format("\n{calling_status}", when="is_calling"),
            Format("\n{manual_prompt}", when="show_manual"),
            Format("\n{result_text}", when="has_result"),
            CALL_BUTTON,
            MANUAL_REACHED_BUTTON,
            MANUAL_NOT_REACHED_BUTTON,
            BACK_BUTTON,
            getter=contact_card_getter,
            state=ManagerSG.contact_card,
        ),
        name="manager_dialog",
    )
```

**Step 2: Update widget definitions in `contact_card.py`**

Replace old REACHED/NOT_REACHED buttons with new ones using `show_manual` flag:

```python
CALL_BUTTON = Button(
    text=Const(ManagerTemplates.btn_call()),
    id="call",
    on_click=on_call,
    when="show_call",
)

MANUAL_REACHED_BUTTON = Button(
    text=Const(ManagerTemplates.btn_reached()),
    id="reached",
    on_click=on_reached,
    when="show_manual",
)

MANUAL_NOT_REACHED_BUTTON = Button(
    text=Const(ManagerTemplates.btn_not_reached()),
    id="not_reached",
    on_click=on_not_reached,
    when="show_manual",
)

BACK_BUTTON = SwitchTo(
    text=Const(ManagerTemplates.btn_back()),
    id="to_batch_list",
    state=ManagerSG.batch_list,
    when="show_back",
)
```

**Step 3: Update `_record_result` to clear `call_initiated_at`**

```python
async def _record_result(call_state: str, dialog_manager: DialogManager) -> None:
    """Update call_state in FSM batch, clear timer, switch to batch list."""
    contact_id: int = dialog_manager.dialog_data["contact_id"]
    batch: list[BatchEntry] = dialog_manager.dialog_data["batch"]
    for entry in batch:
        if entry["contact_id"] == contact_id:
            entry["call_state"] = call_state
            break
    dialog_manager.dialog_data.pop("call_initiated_at", None)
    await dialog_manager.switch_to(ManagerSG.batch_list)
```

**Step 4: Run full test suite**

Run: `pytest tests/features/trainee/ -v`
Expected: ALL PASS

**Step 5: Commit**

```bash
git add call_bot/features/trainee/dialog/ tests/
git commit -m "feat(trainee): update dialog widgets for call flow states"
```

---

## Task 5: /start protection + batch persistence across RESET_STACK (25.4)

**Files:**
- Modify: `call_bot/features/trainee/handlers/start.py`
- Modify: `call_bot/features/trainee/templates.py` (add wait_for_call template)
- Test: `tests/features/trainee/handlers/test_start.py`

**Step 1: Write failing tests**

```python
@pytest.mark.asyncio
async def test_start_blocked_during_active_call() -> None:
    """If call_initiated_at < 120s ago, /start is blocked."""
    state = AsyncMock(spec=FSMContext)
    state.get_data.return_value = {"call_initiated_at": time.time() - 60}
    dialog_manager = AsyncMock(spec=DialogManager)
    message = AsyncMock(spec=Message)

    await cmd_start(message, dialog_manager, state)

    message.answer.assert_awaited_once()
    dialog_manager.start.assert_not_called()


@pytest.mark.asyncio
async def test_start_allowed_after_timeout() -> None:
    """If call_initiated_at > 120s ago, /start proceeds."""
    state = AsyncMock(spec=FSMContext)
    state.get_data.return_value = {"call_initiated_at": time.time() - 130}
    dialog_manager = AsyncMock(spec=DialogManager)
    message = AsyncMock(spec=Message)

    await cmd_start(message, dialog_manager, state)

    dialog_manager.start.assert_awaited_once()


@pytest.mark.asyncio
async def test_start_preserves_batch_across_reset() -> None:
    """Batch from FSM context is restored to dialog_data after RESET_STACK."""
    batch = [{"contact_id": 1, "call_state": "reached"}]
    state = AsyncMock(spec=FSMContext)
    state.get_data.return_value = {"batch_backup": batch}
    dialog_manager = AsyncMock(spec=DialogManager)
    dialog_manager.dialog_data = {}
    message = AsyncMock(spec=Message)

    await cmd_start(message, dialog_manager, state)

    # Verify batch was saved to FSM before reset and restored after
```

**Step 2: Run tests to verify they fail**

Expected: FAIL — current /start has no protection.

**Step 3: Implement /start protection**

Add template:
```python
@staticmethod
def wait_for_call() -> str:
    return _t(
        ru="⏳ Дождитесь результата звонка",
        uz="⏳ Qo'ng'iroq natijasini kuting",
    )
```

Rewrite `start.py`:
```python
"""Handler: /start — launches the trainee dialog with call protection."""

import time

from aiogram import Router
from aiogram.filters import CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import Message
from aiogram_dialog import DialogManager, StartMode

from call_bot.features.trainee.states import ManagerSG
from call_bot.features.trainee.templates import ManagerTemplates

_START_PROTECTION_TIMEOUT = 120  # seconds


def create_start_router() -> Router:
    """Create start router with call protection."""
    router = Router(name="manager_start_handler")

    @router.message(CommandStart())
    async def cmd_start(
        message: Message, dialog_manager: DialogManager, state: FSMContext
    ) -> None:
        """Launch trainee dialog, protecting active calls."""
        fsm_data = await state.get_data()

        # Check active call protection
        call_initiated_at: float | None = fsm_data.get("call_initiated_at")
        if call_initiated_at is not None:
            elapsed = time.time() - call_initiated_at
            if elapsed < _START_PROTECTION_TIMEOUT:
                await message.answer(ManagerTemplates.wait_for_call())
                return
            # Timeout expired — clear stale timestamp
            await state.update_data(call_initiated_at=None)

        # Save batch to FSM context before RESET_STACK (dialog_data will be cleared)
        batch_backup = dialog_manager.dialog_data.get("batch") if dialog_manager.has_context() else None
        last_contact_id = dialog_manager.dialog_data.get("last_contact_id") if dialog_manager.has_context() else None
        sip_line = dialog_manager.dialog_data.get("sip_line") if dialog_manager.has_context() else None

        await dialog_manager.start(ManagerSG.batch_list, mode=StartMode.RESET_STACK)

        # Restore batch from backup if available
        if batch_backup is not None:
            dialog_manager.dialog_data["batch"] = batch_backup
            if last_contact_id is not None:
                dialog_manager.dialog_data["last_contact_id"] = last_contact_id
            if sip_line is not None:
                dialog_manager.dialog_data["sip_line"] = sip_line

    return router
```

**Important:** `call_initiated_at` must be stored in FSM context (survives RESET_STACK), not in dialog_data. Update `on_call` in `contact_card.py` to also save to FSM:

In `on_call`, after setting `dialog_manager.dialog_data["call_initiated_at"]`:
```python
# Also save to FSM context (survives /start RESET_STACK)
await dialog_manager.middleware_data["state"].update_data(
    call_initiated_at=dialog_manager.dialog_data["call_initiated_at"]
)
```

And in `_record_result`, clear from FSM too:
```python
dialog_manager.dialog_data.pop("call_initiated_at", None)
# Clear from FSM context too
state: FSMContext = dialog_manager.middleware_data["state"]
await state.update_data(call_initiated_at=None)
```

**Step 4: Run tests**

Run: `pytest tests/features/trainee/handlers/test_start.py -v`
Expected: ALL PASS

**Step 5: Commit**

```bash
git add call_bot/features/trainee/handlers/start.py call_bot/features/trainee/dialog/windows/contact_card.py call_bot/features/trainee/templates.py tests/
git commit -m "feat(trainee): protect /start during active call, preserve batch across reset"
```

---

## Task 6: Onboarding on every /start (25.6 simplified)

No DB tracking. Every `/start` → onboarding instructions → "Понятно" → batch_list (with preserved batch).

**Files:**
- Modify: `call_bot/features/trainee/states.py` (add onboarding state)
- Modify: `call_bot/features/trainee/templates.py` (add onboarding text + button)
- Create: `call_bot/features/trainee/dialog/windows/onboarding.py`
- Modify: `call_bot/features/trainee/dialog/__init__.py` (add onboarding Window)
- Modify: `call_bot/features/trainee/handlers/start.py` (always start on onboarding)
- Remove: `call_bot/features/trainee/handlers/help.py` (instructions moved to onboarding)
- Modify: `call_bot/features/trainee/handlers/__init__.py` (remove help_router)
- Modify: `main.py` (delete_my_commands + TelegramRetryAfter handling)
- Test: `tests/features/trainee/test_onboarding.py`

**Step 1: Add state**

```python
# states.py
class ManagerSG(StatesGroup):
    """Three-window trainee flow: onboarding -> batch list -> contact card."""

    onboarding = State()
    batch_list = State()
    contact_card = State()
```

**Step 2: Add templates**

```python
@staticmethod
def onboarding_text() -> str:
    return _t(
        ru=(
            "👋 Добро пожаловать!\n\n"
            "Как работать с ботом:\n"
            "1. Вы получите список из 10 контактов\n"
            "2. Нажмите на номер — откроется анкета\n"
            "3. Нажмите «Позвонить» — начнётся звонок\n"
            "4. Отметьте результат: дозвонились или нет\n"
            "5. Когда все обработаны — нажмите «Новый список»"
        ),
        uz=(
            "👋 Xush kelibsiz!\n\n"
            "Bot bilan ishlash:\n"
            "1. 10 ta kontakt ro'yxati chiqadi\n"
            "2. Raqamni bosing — anketa ochiladi\n"
            "3. «Qo'ng'iroq qilish» bosing — qo'ng'iroq boshlanadi\n"
            "4. Natijani belgilang\n"
            "5. Barcha kontaktlar tugagach — «Yangi ro'yxat» bosing"
        ),
    )

@staticmethod
def btn_understood() -> str:
    return _t(ru="✅ Понятно", uz="✅ Tushunarli")
```

**Step 3: Create onboarding window (no DI, no DB)**

```python
# call_bot/features/trainee/dialog/windows/onboarding.py
"""Onboarding window — instruction screen shown on every /start."""

from aiogram.types import CallbackQuery
from aiogram_dialog import DialogManager
from aiogram_dialog.widgets.kbd import Button
from aiogram_dialog.widgets.text import Const

from call_bot.features.trainee.states import ManagerSG
from call_bot.features.trainee.templates import ManagerTemplates


async def onboarding_getter(**_kwargs: object) -> dict[str, str]:
    return {"onboarding_text": ManagerTemplates.onboarding_text()}


async def on_understood(
    callback: CallbackQuery,
    _widget: Button,
    dialog_manager: DialogManager,
) -> None:
    """Switch to batch list. Batch already restored by /start handler."""
    await dialog_manager.switch_to(ManagerSG.batch_list)
    await callback.answer()


UNDERSTOOD_BUTTON = Button(
    text=Const(ManagerTemplates.btn_understood()),
    id="understood",
    on_click=on_understood,
)
```

**Step 4: Update dialog to include onboarding Window**

```python
# dialog/__init__.py
from call_bot.features.trainee.dialog.windows.onboarding import (
    UNDERSTOOD_BUTTON,
    onboarding_getter,
)

def create_dialog() -> Dialog:
    return Dialog(
        Window(
            Format("{onboarding_text}"),
            UNDERSTOOD_BUTTON,
            getter=onboarding_getter,
            state=ManagerSG.onboarding,
        ),
        Window(
            # ... batch_list (unchanged)
        ),
        Window(
            # ... contact_card (unchanged)
        ),
        name="manager_dialog",
    )
```

**Step 5: Update /start — always onboarding, restore batch**

```python
# start.py
"""Handler: /start — launches the trainee dialog with call protection."""

import time

from aiogram import Router
from aiogram.filters import CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import Message
from aiogram_dialog import DialogManager, StartMode

from call_bot.features.trainee.states import ManagerSG
from call_bot.features.trainee.templates import ManagerTemplates

_START_PROTECTION_TIMEOUT = 120  # seconds


def create_start_router() -> Router:
    router = Router(name="manager_start_handler")

    @router.message(CommandStart())
    async def cmd_start(
        message: Message, dialog_manager: DialogManager, state: FSMContext
    ) -> None:
        """Always show onboarding, then batch list with preserved progress."""
        fsm_data = await state.get_data()

        # Call protection
        call_initiated_at: float | None = fsm_data.get("call_initiated_at")
        if call_initiated_at is not None:
            elapsed = time.time() - call_initiated_at
            if elapsed < _START_PROTECTION_TIMEOUT:
                await message.answer(ManagerTemplates.wait_for_call())
                return
            await state.update_data(call_initiated_at=None)

        # Batch backup before RESET_STACK
        batch_backup = dialog_manager.dialog_data.get("batch") if dialog_manager.has_context() else None
        last_contact_id = dialog_manager.dialog_data.get("last_contact_id") if dialog_manager.has_context() else None
        sip_line = dialog_manager.dialog_data.get("sip_line") if dialog_manager.has_context() else None

        # Always start on onboarding
        await dialog_manager.start(ManagerSG.onboarding, mode=StartMode.RESET_STACK)

        # Restore batch to new dialog_data (survives switch_to batch_list)
        if batch_backup is not None:
            dialog_manager.dialog_data["batch"] = batch_backup
            if last_contact_id is not None:
                dialog_manager.dialog_data["last_contact_id"] = last_contact_id
            if sip_line is not None:
                dialog_manager.dialog_data["sip_line"] = sip_line

    return router
```

**Step 6: Remove /help handler**

Delete `call_bot/features/trainee/handlers/help.py`.

Update `handlers/__init__.py`:
```python
from call_bot.features.trainee.handlers.start import create_start_router

def register_all(router: Router) -> None:
    router.include_router(create_start_router())
```

**Step 7: Remove command menu + handle rate limit in main.py**

```python
# In main.py imports, add:
from aiogram.exceptions import TelegramAPIError, TelegramRetryAfter

# Replace _setup_bot_info:
async def _setup_bot_info(bot: Bot) -> None:
    """Set bot name/description, remove command menu."""
    try:
        await bot.set_my_name(BotDescriptionTemplates.bot_name())
        await bot.set_my_description(BotDescriptionTemplates.bot_description())
        await bot.set_my_short_description(BotDescriptionTemplates.short_description())
        await bot.delete_my_commands()
    except TelegramRetryAfter as exc:
        logger.warning("bot_info_rate_limited", retry_after=exc.retry_after)
```

Remove unused `BotCommand` import from main.py.

**Step 8: Run tests**

Run: `pytest tests/features/trainee/ -v`
Expected: ALL PASS

**Step 9: Commit**

```bash
git add call_bot/features/trainee/ main.py tests/
git rm call_bot/features/trainee/handlers/help.py
git commit -m "feat(trainee): onboarding on every /start, remove /help and command menu"
```

---

## Task 7: Run full post-work cycle

**Step 1:** `/lint` — ruff + mypy + PyCharm diagnostics, fix all issues
**Step 2:** `/test` — run full test suite, fix failures
**Step 3:** `/test-quality` — hypothesis + mutmut
**Step 4:** `/audit` — complexity, dead code, security, typing, error handling
**Step 5:** `/commit` — final commit
**Step 6:** `/progress` — update PROGRESS.md

---

## Task 8: Update rules after implementation

**Files to update:**
- `.claude/rules/project-structure.md` — add `onboarding.py` window, remove `help.py` handler, update trainee structure
- `.claude/rules/handlers.md` — add pattern "block /start during active call" (FSM context for cross-reset data); remove /help handler reference
- `.claude/rules/middleware.md` — update #6: ManagerAccessMiddleware no longer uses TTLCache (removed for instant activate/deactivate). TopicAccessMiddleware still uses TTLCache (role rarely changes). Remove blanket "TTLCache for denied users" recommendation — apply case by case
- `.claude/rules/development-plan.md` — Phase 25 done, update Current Phase to 25 done

---

## Dependency graph

```
Task 1 (middleware CBQ fix)           ─┐
Task 2 (topic trainee_list)           ─┤── independent, can run in parallel
Task 3 (batch list UI)                ─┘
                                       │
Task 4 (call flow + contact not found) ─── depends on nothing (full getter rewrite)
                                       │
Task 5 (/start protection)            ─── depends on Task 4 (call_initiated_at)
                                       │
Task 6 (onboarding)                   ─── depends on Task 5 (start.py rewrite)
                                       │
Task 7 (post-work cycle)              ─── depends on all above
Task 8 (rules update)                 ─── depends on Task 7
```

Tasks 1–3 are independent and can be dispatched in parallel.
Tasks 4–6 are sequential (each builds on the previous).
