# Phase 20 — Dialog UI: Unitalk Call Button

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Replace `tel:{phone}` link with Unitalk API "Call" button, merge call_result window into contact_card, simplify dialog from 3 windows to 2.

**Architecture:** `on_call_impl` calls `CallInitiator.direct_call()`, returns error message or `None`. Wrapper `on_call` handles Telegram callback answer. Reached/not_reached handlers move from deleted `call_result.py` into `contact_card.py`. `sip_line` stored in `dialog_data` on first batch load; `phone` stored by contact_card getter.

**Tech Stack:** aiogram-dialog, Dishka DI, UnitalkService (Phase 18), FSM batch (Phase 19)

---

## Task 1: Add new templates

**Files:**
- Modify: `call_bot/features/manager/templates.py`

**Step 1: Add call status templates**

After the `# --- Dialog: contact card ---` section, add new templates for call feedback:

```python
# --- Dialog: call status ---

@staticmethod
def call_initiated() -> str:
    return _t(
        ru="📞 Звонок начат...",
        uz="📞 Qo'ng'iroq boshlandi...",
    )

@staticmethod
def call_error_no_sip() -> str:
    return _t(
        ru="⚠️ SIP-линия не настроена. Обратитесь к администратору",
        uz="⚠️ SIP-liniya sozlanmagan. Administratorga murojaat qiling",
    )

@staticmethod
def call_error_sip_busy() -> str:
    return _t(
        ru="⚠️ SIP-линия занята или недоступна",
        uz="⚠️ SIP-liniya band yoki mavjud emas",
    )

@staticmethod
def call_error_wrong_phone() -> str:
    return _t(
        ru="⚠️ Неверный формат номера телефона",
        uz="⚠️ Telefon raqami formati noto'g'ri",
    )

@staticmethod
def call_error_generic() -> str:
    return _t(
        ru="⚠️ Ошибка вызова. Попробуйте позже",
        uz="⚠️ Qo'ng'iroq xatosi. Keyinroq urinib ko'ring",
    )
```

**Step 2: Run test to verify no regression**

Run: `pytest tests/features/test_manager_dialog.py tests/scenarios/test_manager_flow.py -v`
Expected: all existing tests PASS (we only added, didn't change)

**Step 3: Commit**

```bash
git add call_bot/features/trainee/templates.py
git commit -m "feat(phase20): add call status templates for Unitalk integration"
```

---

## Task 2: Write unit tests for on_call_impl (RED)

**Files:**
- Create: `tests/features/test_contact_card.py`

**Step 1: Write test file**

```python
"""Unit tests for contact_card on_call_impl."""

from unittest.mock import AsyncMock

import pytest

from call_bot.errors import (
    SipNotFoundError,
    SipNotReadyError,
    UnitalkError,
    WrongPhoneError,
)
from call_bot.features.trainee.dialog.windows.contact_card import on_call_impl
from call_bot.services.protocols import CallInitiator


class TestOnCallImpl:
    @pytest.mark.asyncio
    async def test_success(self) -> None:
        initiator = AsyncMock(spec=CallInitiator)
        error = await on_call_impl(
            sip_line="10001",
            phone="+998901234567",
            contact_id=42,
            call_initiator=initiator,
        )
        assert error is None
        initiator.direct_call.assert_called_once_with(
            sip="10001",
            number="+998901234567",
            meta="42",
        )

    @pytest.mark.asyncio
    async def test_no_sip_line(self) -> None:
        initiator = AsyncMock(spec=CallInitiator)
        error = await on_call_impl(
            sip_line=None,
            phone="+998901234567",
            contact_id=1,
            call_initiator=initiator,
        )
        assert error is not None
        assert "SIP" in error
        initiator.direct_call.assert_not_called()

    @pytest.mark.asyncio
    async def test_sip_not_found(self) -> None:
        initiator = AsyncMock(spec=CallInitiator)
        initiator.direct_call.side_effect = SipNotFoundError(sip="10001")
        error = await on_call_impl(
            sip_line="10001",
            phone="+998901234567",
            contact_id=1,
            call_initiator=initiator,
        )
        assert error is not None
        assert "SIP" in error

    @pytest.mark.asyncio
    async def test_sip_not_ready(self) -> None:
        initiator = AsyncMock(spec=CallInitiator)
        initiator.direct_call.side_effect = SipNotReadyError(sip="10001")
        error = await on_call_impl(
            sip_line="10001",
            phone="+998901234567",
            contact_id=1,
            call_initiator=initiator,
        )
        assert error is not None

    @pytest.mark.asyncio
    async def test_wrong_phone(self) -> None:
        initiator = AsyncMock(spec=CallInitiator)
        initiator.direct_call.side_effect = WrongPhoneError(phone="+invalid")
        error = await on_call_impl(
            sip_line="10001",
            phone="+invalid",
            contact_id=1,
            call_initiator=initiator,
        )
        assert error is not None

    @pytest.mark.asyncio
    async def test_generic_unitalk_error(self) -> None:
        initiator = AsyncMock(spec=CallInitiator)
        initiator.direct_call.side_effect = UnitalkError("unknown")
        error = await on_call_impl(
            sip_line="10001",
            phone="+998901234567",
            contact_id=1,
            call_initiator=initiator,
        )
        assert error is not None
```

**Step 2: Run tests to verify they FAIL**

Run: `pytest tests/features/test_contact_card.py -v`
Expected: FAIL — `ImportError: cannot import name 'on_call_impl'`

---

## Task 3: Implement on_call_impl (GREEN)

**Files:**
- Modify: `call_bot/features/manager/dialog/windows/contact_card.py`

**Step 1: Add on_call_impl**

Add imports at the top of `contact_card.py`:

```python
import structlog

from call_bot.errors import (
    SipNotFoundError,
    SipNotReadyError,
    UnitalkError,
    WrongPhoneError,
)
from call_bot.services.protocols import CallInitiator, ContactReader
```

Add `on_call_impl` after `contact_card_getter`:

```python
logger = structlog.get_logger(__name__)


async def on_call_impl(
    *,
    sip_line: str | None,
    phone: str,
    contact_id: int,
    call_initiator: CallInitiator,
) -> str | None:
    """Initiate call via Unitalk API.

    Returns error message string on failure, None on success.
    """
    if sip_line is None:
        return ManagerTemplates.call_error_no_sip()

    try:
        await call_initiator.direct_call(
            sip=sip_line,
            number=phone,
            meta=str(contact_id),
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

**Step 2: Run tests to verify they PASS**

Run: `pytest tests/features/test_contact_card.py -v`
Expected: all 6 tests PASS

**Step 3: Commit**

```bash
git add call_bot/features/trainee/dialog/windows/contact_card.py tests/features/test_contact_card.py
git commit -m "feat(phase20): add on_call_impl with Unitalk error handling + tests"
```

---

## Task 4: Store sip_line and phone in dialog_data

**Files:**
- Modify: `call_bot/features/manager/dialog/windows/batch_list.py`
- Modify: `call_bot/features/manager/dialog/windows/contact_card.py`

**Step 1: Store sip_line in batch_list_getter_impl**

In `batch_list_getter_impl`, after `dialog_data["last_contact_id"] = contacts[-1].id` (line 69), add:

```python
        dialog_data["sip_line"] = manager.sip_line
```

Also add `dialog_data["sip_line"] = ...` in the initial check when manager is available. The full change: after line 68 (`dialog_data["batch"] = batch`) and line 69 (`dialog_data["last_contact_id"] = ...`), add the sip_line storage.

**Step 2: Store phone in contact_card_getter wrapper**

In `contact_card_getter` (the `@inject` wrapper), after the `await contact_card_getter_impl(...)` call, add:

```python
    result = await contact_card_getter_impl(
        contact_id=contact_id,
        reader=reader,
    )
    dialog_manager.dialog_data["phone"] = result["phone"]
    return result
```

**Step 3: Run related tests**

Run: `pytest tests/features/test_contact_card.py tests/features/test_manager_dialog.py tests/scenarios/test_manager_flow.py -v`
Expected: all PASS (dialog_data storage is additive)

**Step 4: Commit**

```bash
git add call_bot/features/trainee/dialog/windows/batch_list.py call_bot/features/trainee/dialog/windows/contact_card.py
git commit -m "feat(phase20): store sip_line and phone in dialog_data for on_call"
```

---

## Task 5: Rewrite contact_card — merge call_result + replace buttons

**Files:**
- Modify: `call_bot/features/manager/dialog/windows/contact_card.py`

**Step 1: Add on_call wrapper + move reached/not_reached handlers**

Replace the entire `contact_card.py` with:

```python
"""Contact card window -- call via Unitalk + manual result recording."""

from typing import Any

import structlog
from aiogram.types import CallbackQuery
from aiogram_dialog import DialogManager
from aiogram_dialog.widgets.kbd import Button, SwitchTo
from aiogram_dialog.widgets.text import Const, Format
from dishka.integrations.aiogram_dialog import FromDishka, inject

from call_bot.errors import (
    SipNotFoundError,
    SipNotReadyError,
    UnitalkError,
    WrongPhoneError,
)
from call_bot.features.trainee.states import ManagerSG
from call_bot.features.trainee.templates import ManagerTemplates
from call_bot.services.protocols import CallInitiator, ContactReader

logger = structlog.get_logger(__name__)


# --- Getter ---


async def contact_card_getter_impl(
        *,
        contact_id: int,
        reader: ContactReader,
) -> dict[str, object]:
    """Load contact by id (pure logic)."""
    contact = await reader.get_by_id(contact_id)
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
    return {
        "contact_id": contact.id,
        "phone": contact.phone,
        "name": contact.name or contact.phone,
        "city": contact.city,
        "age": contact.age,
        "card_text": card_text,
    }


@inject
async def contact_card_getter(
        dialog_manager: DialogManager,
        reader: FromDishka[ContactReader],
        **_kwargs: object,
) -> dict[str, object]:
    """DI-wired getter for aiogram-dialog Window."""
    contact_id: int = dialog_manager.dialog_data["contact_id"]
    result = await contact_card_getter_impl(
        contact_id=contact_id,
        reader=reader,
    )
    dialog_manager.dialog_data["phone"] = result["phone"]
    return result


# --- Call handler ---


async def on_call_impl(
        *,
        sip_line: str | None,
        phone: str,
        contact_id: int,
        call_initiator: CallInitiator,
) -> str | None:
    """Initiate call via Unitalk API.

    Returns error message string on failure, None on success.
    """
    if sip_line is None:
        return ManagerTemplates.call_error_no_sip()

    try:
        await call_initiator.direct_call(
            sip=sip_line,
            number=phone,
            meta=str(contact_id),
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


@inject
async def on_call(
        callback: CallbackQuery,
        _widget: Button,
        dialog_manager: DialogManager,
        call_initiator: FromDishka[CallInitiator],
) -> None:
    """DI-wired on_click for call button."""
    contact_id: int = dialog_manager.dialog_data["contact_id"]
    phone: str = dialog_manager.dialog_data["phone"]
    sip_line: str | None = dialog_manager.dialog_data.get("sip_line")

    error = await on_call_impl(
        sip_line=sip_line,
        phone=phone,
        contact_id=contact_id,
        call_initiator=call_initiator,
    )
    if error is not None:
        await callback.answer(error, show_alert=True)
    else:
        await callback.answer(ManagerTemplates.call_initiated())


# --- Result handlers (moved from call_result.py) ---


async def on_reached_impl(
        *,
        contact_id: int,
        dialog_manager: DialogManager,
) -> None:
    """Record reached — update call_state in FSM batch."""
    batch: list[dict[str, Any]] = dialog_manager.dialog_data["batch"]
    for entry in batch:
        if entry["contact_id"] == contact_id:
            entry["call_state"] = "reached"
            break
    await dialog_manager.switch_to(ManagerSG.batch_list)


async def on_not_reached_impl(
        *,
        contact_id: int,
        dialog_manager: DialogManager,
) -> None:
    """Record not reached — update call_state in FSM batch."""
    batch: list[dict[str, Any]] = dialog_manager.dialog_data["batch"]
    for entry in batch:
        if entry["contact_id"] == contact_id:
            entry["call_state"] = "not_reached"
            break
    await dialog_manager.switch_to(ManagerSG.batch_list)


async def on_reached(
        _callback: CallbackQuery,
        _widget: Button,
        dialog_manager: DialogManager,
) -> None:
    """on_click for reached button."""
    contact_id: int = dialog_manager.dialog_data["contact_id"]
    await on_reached_impl(contact_id=contact_id, dialog_manager=dialog_manager)


async def on_not_reached(
        _callback: CallbackQuery,
        _widget: Button,
        dialog_manager: DialogManager,
) -> None:
    """on_click for not reached button."""
    contact_id: int = dialog_manager.dialog_data["contact_id"]
    await on_not_reached_impl(contact_id=contact_id, dialog_manager=dialog_manager)


# --- Widgets ---


CALL_BUTTON = Button(
    text=Const(ManagerTemplates.btn_call()),
    id="call",
    on_click=on_call,
)

REACHED_BUTTON = Button(
    text=Const(ManagerTemplates.btn_reached()),
    id="reached",
    on_click=on_reached,
)

NOT_REACHED_BUTTON = Button(
    text=Const(ManagerTemplates.btn_not_reached()),
    id="not_reached",
    on_click=on_not_reached,
)

BACK_BUTTON = SwitchTo(
    text=Const(ManagerTemplates.btn_back()),
    id="to_batch_list",
    state=ManagerSG.batch_list,
)
```

**Step 2: Run on_call_impl tests to verify they still pass**

Run: `pytest tests/features/test_contact_card.py -v`
Expected: all 6 PASS

**Step 3: Commit**

```bash
git add call_bot/features/trainee/dialog/windows/contact_card.py
git commit -m "feat(phase20): merge call_result into contact_card, add Unitalk call button"
```

---

## Task 6: Update dialog + states — remove third window

**Files:**
- Modify: `call_bot/features/manager/dialog/__init__.py`
- Modify: `call_bot/features/manager/states.py`
- Delete: `call_bot/features/manager/dialog/windows/call_result.py`

**Step 1: Rewrite dialog/__init__.py**

```python
"""Manager dialog — two-window flow for contact calling."""

from aiogram_dialog import Dialog, Window
from aiogram_dialog.widgets.text import Format

from call_bot.features.trainee.dialog.windows.batch_list import (
    NEW_BATCH_BUTTON,
    batch_list_getter,
    batch_list_select,
)
from call_bot.features.trainee.dialog.windows.contact_card import (
    BACK_BUTTON,
    CALL_BUTTON,
    NOT_REACHED_BUTTON,
    REACHED_BUTTON,
    contact_card_getter,
)
from call_bot.features.trainee.states import ManagerSG


def create_dialog() -> Dialog:
    """Create the trainee dialog with 2 windows."""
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
            CALL_BUTTON,
            REACHED_BUTTON,
            NOT_REACHED_BUTTON,
            BACK_BUTTON,
            getter=contact_card_getter,
            state=ManagerSG.contact_card,
        ),
        name="manager_dialog",
    )
```

**Step 2: Update states.py**

```python
"""Manager dialog states."""

from aiogram.fsm.state import State, StatesGroup


class ManagerSG(StatesGroup):
    """Two-window trainee flow: batch list -> contact card."""

    batch_list = State()
    contact_card = State()
```

**Step 3: Delete call_result.py**

```bash
rm call_bot/features/trainee/dialog/windows/call_result.py
```

**Step 4: Verify import works**

Run: `python -c "from call_bot.features.manager.dialog import create_dialog; print('OK')"`
Expected: OK

**Step 5: Commit**

```bash
git add call_bot/features/trainee/dialog/__init__.py call_bot/features/trainee/states.py
git rm call_bot/features/trainee/dialog/windows/call_result.py
git commit -m "feat(phase20): simplify dialog to 2 windows, delete call_result"
```

---

## Task 7: Update existing tests

**Files:**
- Modify: `tests/features/test_manager_dialog.py`
- Modify: `tests/scenarios/test_manager_flow.py`

**Step 1: Update test_manager_dialog.py**

```python
"""Tests for trainee dialog assembly."""

from aiogram_dialog import Dialog

from call_bot.features.trainee.dialog import create_dialog
from call_bot.features.trainee.states import ManagerSG


class TestManagerDialog:
    def test_is_dialog(self) -> None:
        dialog = create_dialog()
        assert isinstance(dialog, Dialog)

    def test_has_two_windows(self) -> None:
        dialog = create_dialog()
        assert len(dialog.windows) == 2

    def test_windows_have_correct_states(self) -> None:
        dialog = create_dialog()
        states = {w.get_state() for w in dialog.windows.values()}
        expected = {ManagerSG.batch_list, ManagerSG.contact_card}
        assert states == expected

    def test_has_name(self) -> None:
        dialog = create_dialog()
        assert dialog.name == "manager_dialog"
```

**Step 2: Update test_manager_flow.py**

Key changes:
- `_make_test_manager()` — add `sip_line="10001"`
- `MockHolder` — add `call_initiator = AsyncMock(spec=CallInitiator)`
- `_MockProvider` — add `@provide` for `CallInitiator`
- Test flows — remove "Результат" intermediate step, click reached/not_reached directly on contact_card
- New test — `test_call_button_initiates_call` verifying `call_initiator.direct_call` is called

```python
"""Scenario tests — full trainee dialog flow with MockTelegramBot."""

from collections.abc import AsyncIterator
from datetime import UTC, datetime
from unittest.mock import AsyncMock

import pytest
import pytest_asyncio
from aiogram import Dispatcher
from aiogram.fsm.storage.memory import MemoryStorage
from dishka import Provider, Scope, make_async_container, provide
from dishka.integrations.aiogram import setup_dishka

from call_bot.models.contact import Contact
from call_bot.models.enums import ManagerRole
from call_bot.models.manager import Manager
from call_bot.services.batch_service import BatchService
from call_bot.services.protocols import CallInitiator, ContactReader, ManagerReader
from main import create_dp
from tests.mock_server import MockTelegramBot

DEFAULT_USER_ID = 123456789


def _make_test_manager() -> Manager:
    return Manager(
        id=1,
        telegram_id=DEFAULT_USER_ID,
        name="Test Manager",
        real_name=None,
        role=ManagerRole.MANAGER,
        is_active=True,
        sip_line="10001",
        created_at=datetime(2026, 1, 1, tzinfo=UTC),
    )


class MockHolder:
    def __init__(self) -> None:
        self.batch_service = AsyncMock(spec=BatchService)
        self.contact_reader = AsyncMock(spec=ContactReader)
        self.manager_reader = AsyncMock(spec=ManagerReader)
        self.call_initiator = AsyncMock(spec=CallInitiator)
        self.manager_reader.get_by_telegram_id.return_value = _make_test_manager()
        self.manager_reader.get_active_by_role.return_value = [_make_test_manager()]
        self.batch_service.calc_start_position.return_value = 0


class _MockProvider(Provider):
    scope = Scope.REQUEST

    def __init__(self, holder: MockHolder) -> None:
        super().__init__()
        self._holder = holder

    @provide
    def batch_service(self) -> BatchService:
        return self._holder.batch_service

    @provide
    def contact_reader(self) -> ContactReader:
        return self._holder.contact_reader

    @provide
    def manager_reader(self) -> ManagerReader:
        return self._holder.manager_reader

    @provide
    def call_initiator(self) -> CallInitiator:
        return self._holder.call_initiator


def _make_contact(
    contact_id: int,
    phone: str,
    name: str | None = None,
) -> Contact:
    now = datetime.now(UTC)
    return Contact(
        id=contact_id,
        phone=phone,
        name=name,
        created_at=now,
        updated_at=now,
    )


@pytest.fixture
def holder() -> MockHolder:
    return MockHolder()


@pytest_asyncio.fixture
async def dp(holder: MockHolder) -> AsyncIterator[Dispatcher]:
    dp = create_dp(storage=MemoryStorage())
    container = make_async_container(_MockProvider(holder))
    setup_dishka(container=container, router=dp, auto_inject=True)
    yield dp
    await container.close()


class TestManagerFullFlow:
    """Full trainee flow: /start -> contact -> call -> result -> done."""

    @pytest.mark.asyncio
    async def test_start_to_reached(
        self,
        dp: Dispatcher,
        holder: MockHolder,
    ) -> None:
        """/start -> contact -> Дозвонилась -> back to list."""
        contact = _make_contact(1, "+79001111111", "Anna")
        holder.batch_service.get_batch.return_value = [contact]
        holder.contact_reader.get_by_id.return_value = contact

        async with MockTelegramBot(dp) as bot:
            # Step 1: /start -> batch list
            await bot.send_message("/start")
            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            assert "Контакты для обзвона" in last.text

            # Step 2: click contact -> contact card
            await bot.click_button_by_text("⬜ 1")
            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            assert "+79001111111" in last.text

            # Step 3: click Дозвонилась -> back to batch list with ✅
            await bot.click_button_by_text("Дозвонилась")
            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            assert "Контакты для обзвона" in last.text

    @pytest.mark.asyncio
    async def test_start_to_not_reached(
        self,
        dp: Dispatcher,
        holder: MockHolder,
    ) -> None:
        """/start -> contact -> not reached."""
        contact = _make_contact(2, "+79002222222", "Maria")
        holder.batch_service.get_batch.return_value = [contact]
        holder.contact_reader.get_by_id.return_value = contact

        async with MockTelegramBot(dp) as bot:
            await bot.send_message("/start")
            await bot.click_button_by_text("⬜ 1")
            await bot.click_button_by_text("Не дозвонилась")

            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            assert "Контакты для обзвона" in last.text

    @pytest.mark.asyncio
    async def test_call_button_initiates_call(
        self,
        dp: Dispatcher,
        holder: MockHolder,
    ) -> None:
        """/start -> contact -> Позвонить -> UnitalkService called."""
        contact = _make_contact(1, "+79001111111", "Anna")
        holder.batch_service.get_batch.return_value = [contact]
        holder.contact_reader.get_by_id.return_value = contact

        async with MockTelegramBot(dp) as bot:
            await bot.send_message("/start")
            await bot.click_button_by_text("⬜ 1")

            # Click call — initiates Unitalk call, stays on card
            await bot.click_button_by_text("Позвонить")

            holder.call_initiator.direct_call.assert_called_once_with(
                sip="10001",
                number="+79001111111",
                meta="1",
            )

            # Card is still shown (no window switch)
            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            assert "+79001111111" in last.text

    @pytest.mark.asyncio
    async def test_back_to_list_from_card(
        self,
        dp: Dispatcher,
        holder: MockHolder,
    ) -> None:
        """/start -> contact -> back button -> batch list."""
        contact = _make_contact(3, "+79003333333", "Elena")
        holder.batch_service.get_batch.return_value = [contact]
        holder.contact_reader.get_by_id.return_value = contact

        async with MockTelegramBot(dp) as bot:
            await bot.send_message("/start")
            await bot.click_button_by_text("⬜ 1")

            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            assert "+79003333333" in last.text

            await bot.click_button_by_text("К списку")

            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            assert "Контакты для обзвона" in last.text

    @pytest.mark.asyncio
    async def test_multiple_contacts_in_batch(
        self,
        dp: Dispatcher,
        holder: MockHolder,
    ) -> None:
        """/start with 3 contacts -> all shown as numbered buttons."""
        contacts = [
            _make_contact(1, "+79001111111", "Anna"),
            _make_contact(2, "+79002222222", "Maria"),
            _make_contact(3, "+79003333333", "Elena"),
        ]
        holder.batch_service.get_batch.return_value = contacts
        holder.contact_reader.get_by_id.return_value = contacts[1]

        async with MockTelegramBot(dp) as bot:
            await bot.send_message("/start")

            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            assert "(3)" in last.text

            await bot.click_button_by_text("⬜ 2")

            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            assert "+79002222222" in last.text

    @pytest.mark.asyncio
    async def test_empty_batch_shows_exhausted(
        self,
        dp: Dispatcher,
        holder: MockHolder,
    ) -> None:
        """/start with no contacts -> shows exhausted message."""
        from call_bot.errors import BatchExhaustedError

        holder.batch_service.get_batch.side_effect = BatchExhaustedError()

        async with MockTelegramBot(dp) as bot:
            await bot.send_message("/start")

            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            assert "Нет контактов" in last.text
```

**Step 3: Run all related tests**

Run: `pytest tests/features/test_manager_dialog.py tests/features/test_contact_card.py tests/scenarios/test_manager_flow.py -v`
Expected: all PASS

**Step 4: Commit**

```bash
git add tests/features/test_manager_dialog.py tests/scenarios/test_manager_flow.py
git commit -m "test(phase20): update dialog and scenario tests for 2-window flow"
```

---

## Task 8: Clean up templates + help text

**Files:**
- Modify: `call_bot/features/manager/templates.py`

**Step 1: Remove dead templates**

Remove these methods (no longer used):
- `btn_result()` — was for RESULT_BUTTON → call_result window
- `result_header()` — was for call_result window header
- `call_result_saved()` — was dead code (never used in call_result.py)

**Step 2: Update help_instruction()**

Replace with updated flow (no "Результат" step):

```python
@staticmethod
def help_instruction() -> str:
    return _t(
        ru=(
            "Как работать с ботом:\n\n"
            "1. Нажмите /start — вы получите список из 10 контактов\n"
            "2. Нажмите на номер контакта — откроется анкета\n"
            "3. Нажмите «📞 Позвонить» — начнётся звонок\n"
            "4. Отметьте: «Дозвонилась» или «Не дозвонилась»\n"
            "5. Бот вернёт вас к списку\n"
            "6. Когда все контакты обработаны — нажмите «Новый список»"
        ),
        uz=(
            "Bot bilan ishlash:\n\n"
            "1. /start bosing — 10 ta kontakt ro\u2018yxati chiqadi\n"
            "2. Kontakt raqamini bosing — anketa ochiladi\n"
            "3. «📞 Qo'ng'iroq qilish» tugmasini bosing — qo'ng'iroq boshlanadi\n"
            "4. Belgilang: «Javob berdi» yoki «Javob bermadi»\n"
            "5. Bot sizni ro\u2018yxatga qaytaradi\n"
            "6. Barcha kontaktlar tugagach — «Yangi ro\u2018yxat» bosing"
        ),
    )
```

**Step 3: Run tests**

Run: `pytest tests/features/test_contact_card.py tests/features/test_manager_dialog.py tests/scenarios/test_manager_flow.py -v`
Expected: all PASS

**Step 4: Commit**

```bash
git add call_bot/features/trainee/templates.py
git commit -m "chore(phase20): remove dead templates, update help instructions"
```

---

## Task 9: Update rules

**Files:**
- Modify: `.claude/rules/handlers.md`
- Modify: `.claude/rules/development-plan.md`

**Step 1: Update handlers.md**

Remove/update references to `ManagerSG.call_result` and third window:
- Rule 1: change "three-window flow" → "two-window flow"
- Remove references to `call_result.py` window
- Add description of "Call" button flow with `on_call` → `CallInitiator.direct_call()`
- Add description of reached/not_reached buttons in contact_card window

**Step 2: Update development-plan.md**

Mark Phase 20 as complete with commit hash. Add summary of changes.

**Step 3: Commit**

```bash
git add .claude/rules/handlers.md .claude/rules/development-plan.md
git commit -m "docs(phase20): update rules for 2-window dialog with Unitalk call"
```

---

## Post-implementation: Full cycle

**Full cycle** — after each development phase:
1. `/lint` — ruff + mypy + PyCharm diagnostics, fix all issues
2. `/test` — write tests, run them, fix failures
3. `/test-quality` — hypothesis + mutmut, verify test quality
4. `/audit` — audit: complexity, dead code, security, typing, error handling
5. `/commit` — commit the result
6. `/progress` — update PROGRESS.md

---

## Summary of changes

| File | Action | Description |
|------|--------|-------------|
| `templates.py` | Modify | Add 5 call status templates, remove 3 dead ones, update help |
| `contact_card.py` | Rewrite | Add `on_call_impl` + `on_call`, move reached/not_reached, replace `Url` with `Button` |
| `batch_list.py` | Modify | Store `sip_line` in `dialog_data` |
| `dialog/__init__.py` | Rewrite | 2-window dialog (batch_list + contact_card) |
| `states.py` | Modify | Remove `call_result` state |
| `call_result.py` | Delete | Handlers moved to `contact_card.py` |
| `test_manager_dialog.py` | Modify | Expect 2 windows |
| `test_manager_flow.py` | Rewrite | Updated flows + new call test + `CallInitiator` mock |
| `test_contact_card.py` | Create | 6 unit tests for `on_call_impl` |
| `handlers.md` | Modify | Update dialog window descriptions |
| `development-plan.md` | Modify | Mark Phase 20 complete |
