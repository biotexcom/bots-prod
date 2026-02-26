# Phase 5: Manager Dialogs — Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Build the manager-facing UI — three aiogram-dialog windows (batch list, contact card, call result), dialog states, message templates, and /start handler.

**Architecture:** Presentation layer (`dialogs/` + `handlers/` + `states/` + `templates/`) wired to existing services via Dishka DI. Dialogs use getters for data, on_click for actions, and `dialog_manager.dialog_data` for inter-window state. All texts live in `templates/messages.py`.

**Tech Stack:** aiogram-dialog 2.5+ (Window, Dialog, Select, Button, Url, Format, Back), Dishka (FromDishka in getters/on_click via `dishka.integrations.aiogram_dialog`), aiogram 3.25+ (Router, StatesGroup)

---

### Task 1: Dialog States

**Files:**
- Create: `call_bot/states/__init__.py`
- Create: `call_bot/states/manager.py`
- Test: `tests/states/__init__.py`
- Test: `tests/states/test_manager.py`

**Step 1: Write the failing test**

```python
# tests/states/__init__.py
# (empty)

# tests/states/test_manager.py
"""Tests for ManagerSG states group."""

from aiogram.fsm.state import StatesGroup

from call_bot.states.manager import ManagerSG


class TestManagerSG:
    def test_is_states_group(self) -> None:
        assert issubclass(ManagerSG, StatesGroup)

    def test_has_batch_list_state(self) -> None:
        assert hasattr(ManagerSG, "batch_list")

    def test_has_contact_card_state(self) -> None:
        assert hasattr(ManagerSG, "contact_card")

    def test_has_call_result_state(self) -> None:
        assert hasattr(ManagerSG, "call_result")

    def test_has_exactly_three_states(self) -> None:
        states = ManagerSG.__all_states__
        assert len(states) == 3
```

**Step 2: Run test to verify it fails**

Run: `pytest tests/states/test_manager.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'call_bot.states'`

**Step 3: Write minimal implementation**

```python
# call_bot/states/__init__.py
# (empty)

# call_bot/states/manager.py
"""Manager dialog states."""

from aiogram.fsm.state import State, StatesGroup


class ManagerSG(StatesGroup):
    """Three-window manager flow: batch list → contact card → call result."""

    batch_list = State()
    contact_card = State()
    call_result = State()
```

**Step 4: Run test to verify it passes**

Run: `pytest tests/states/test_manager.py -v`
Expected: 5 PASSED

**Step 5: Commit**

```
feat: add ManagerSG dialog states (batch_list, contact_card, call_result)
```

---

### Task 2: Message Templates

**Files:**
- Create: `call_bot/templates/__init__.py`
- Create: `call_bot/templates/messages.py`
- Test: `tests/templates/__init__.py`
- Test: `tests/templates/test_messages.py`

**Step 1: Write the failing test**

```python
# tests/templates/__init__.py
# (empty)

# tests/templates/test_messages.py
"""Tests for manager message templates."""

import dataclasses

import pytest

from call_bot.templates.messages import ManagerTemplates


class TestManagerTemplates:
    def test_is_frozen_dataclass(self) -> None:
        assert dataclasses.is_dataclass(ManagerTemplates)
        with pytest.raises(dataclasses.FrozenInstanceError):
            t = ManagerTemplates()
            t.x = 1  # type: ignore[attr-defined]

    def test_batch_header(self) -> None:
        result = ManagerTemplates.batch_header(count=10)
        assert "10" in result

    def test_batch_header_zero(self) -> None:
        result = ManagerTemplates.batch_header(count=0)
        assert "0" in result

    def test_batch_empty(self) -> None:
        result = ManagerTemplates.batch_empty()
        assert isinstance(result, str)
        assert len(result) > 0

    def test_contact_card(self) -> None:
        result = ManagerTemplates.contact_card(
            phone="+79001234567",
            name="Anna",
            city="Moscow",
            age=28,
            height=170,
            weight=60,
            children_count=1,
            has_cesarean=False,
            blood_type="II+",
        )
        assert "+79001234567" in result
        assert "Anna" in result
        assert "Moscow" in result
        assert "28" in result

    def test_contact_card_minimal(self) -> None:
        result = ManagerTemplates.contact_card(
            phone="+79001234567",
            name=None,
            city=None,
            age=None,
            height=None,
            weight=None,
            children_count=None,
            has_cesarean=None,
            blood_type=None,
        )
        assert "+79001234567" in result

    def test_contact_card_omits_none_fields(self) -> None:
        result = ManagerTemplates.contact_card(
            phone="+79001234567",
            name=None,
            city=None,
            age=None,
            height=None,
            weight=None,
            children_count=None,
            has_cesarean=None,
            blood_type=None,
        )
        # Should not contain labels for None fields
        lines = result.strip().split("\n")
        # Only phone line should be present (plus maybe a header)
        assert len(lines) <= 2

    def test_call_result_saved(self) -> None:
        result = ManagerTemplates.call_result_saved(reached=True)
        assert isinstance(result, str)
        assert len(result) > 0

    def test_call_result_saved_not_reached(self) -> None:
        result = ManagerTemplates.call_result_saved(reached=False)
        assert isinstance(result, str)
        assert len(result) > 0

    def test_call_result_reached_differs_from_not_reached(self) -> None:
        reached = ManagerTemplates.call_result_saved(reached=True)
        not_reached = ManagerTemplates.call_result_saved(reached=False)
        assert reached != not_reached
```

**Step 2: Run test to verify it fails**

Run: `pytest tests/templates/test_messages.py -v`
Expected: FAIL — `ModuleNotFoundError`

**Step 3: Write minimal implementation**

```python
# call_bot/templates/__init__.py
# (empty)

# call_bot/templates/messages.py
"""Bot message templates — all user-facing texts in one place."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class ManagerTemplates:
    """Manager-facing message templates. All methods are @staticmethod."""

    @staticmethod
    def batch_header(*, count: int) -> str:
        return f"Контакты для обзвона ({count}):"

    @staticmethod
    def batch_empty() -> str:
        return "Нет контактов для обзвона. Все контакты обработаны!"

    @staticmethod
    def contact_card(
        *,
        phone: str,
        name: str | None,
        city: str | None,
        age: int | None,
        height: int | None,
        weight: int | None,
        children_count: int | None,
        has_cesarean: bool | None,
        blood_type: str | None,
    ) -> str:
        lines: list[str] = [f"📋 Карточка контакта"]
        lines.append(f"📞 {phone}")
        if name is not None:
            lines.append(f"👤 {name}")
        if city is not None:
            lines.append(f"🏙 {city}")
        if age is not None:
            lines.append(f"🎂 Возраст: {age}")
        if height is not None:
            lines.append(f"📏 Рост: {height} см")
        if weight is not None:
            lines.append(f"⚖️ Вес: {weight} кг")
        if children_count is not None:
            lines.append(f"👶 Детей: {children_count}")
        if has_cesarean is not None:
            cesarean_text = "Да" if has_cesarean else "Нет"
            lines.append(f"🏥 Кесарево: {cesarean_text}")
        if blood_type is not None:
            lines.append(f"🩸 Группа крови: {blood_type}")
        return "\n".join(lines)

    @staticmethod
    def call_result_saved(*, reached: bool) -> str:
        if reached:
            return "✅ Результат сохранён: Дозвонилась"
        return "❌ Результат сохранён: Не дозвонилась"
```

**Step 4: Run test to verify it passes**

Run: `pytest tests/templates/test_messages.py -v`
Expected: 10 PASSED

**Step 5: Commit**

```
feat: add ManagerTemplates with batch/card/result texts
```

---

### Task 3: Batch List Window

**Files:**
- Create: `call_bot/dialogs/__init__.py`
- Create: `call_bot/dialogs/manager/__init__.py`
- Create: `call_bot/dialogs/manager/windows/__init__.py`
- Create: `call_bot/dialogs/manager/windows/batch_list.py`
- Test: `tests/dialogs/__init__.py`
- Test: `tests/dialogs/test_batch_list.py`

**Context:**
- The getter calls `BatchService.get_batch()` which returns `list[Contact]`.
- If `BatchExhaustedError` is raised, getter catches it and returns `{"contacts": [], "count": 0, "is_empty": True}`.
- `Select` widget renders numbered contacts `[1] Name (phone)`.
- `on_click` stores `contact_id` in `dialog_data` and switches to `contact_card`.
- DI: import `FromDishka` and `inject` from `dishka.integrations.aiogram_dialog`.

**Step 1: Write the failing test for the getter**

```python
# tests/dialogs/__init__.py
# (empty)

# tests/dialogs/test_batch_list.py
"""Tests for batch list window getter and on_click."""

from datetime import UTC, datetime
from unittest.mock import AsyncMock

import pytest

from call_bot.dialogs.manager.windows.batch_list import (
    batch_list_getter,
    on_contact_selected,
)
from call_bot.errors import BatchExhaustedError
from call_bot.models.contact import Contact


def _make_contact(contact_id: int, phone: str, name: str | None = None) -> Contact:
    now = datetime.now(UTC)
    return Contact(id=contact_id, phone=phone, name=name, created_at=now, updated_at=now)


class TestBatchListGetter:
    @pytest.mark.asyncio
    async def test_returns_contacts_list(self) -> None:
        batch_service = AsyncMock()
        batch_service.get_batch.return_value = [
            _make_contact(1, "+79001111111", "Anna"),
            _make_contact(2, "+79002222222", "Maria"),
        ]
        dialog_manager = AsyncMock()

        result = await batch_list_getter(
            dialog_manager=dialog_manager,
            batch_service=batch_service,
        )

        assert result["count"] == 2
        assert result["is_empty"] is False
        assert len(result["contacts"]) == 2
        assert result["contacts"][0]["id"] == 1
        assert result["contacts"][0]["display"] == "Anna"

    @pytest.mark.asyncio
    async def test_uses_phone_when_name_is_none(self) -> None:
        batch_service = AsyncMock()
        batch_service.get_batch.return_value = [
            _make_contact(1, "+79001111111", None),
        ]
        dialog_manager = AsyncMock()

        result = await batch_list_getter(
            dialog_manager=dialog_manager,
            batch_service=batch_service,
        )

        assert result["contacts"][0]["display"] == "+79001111111"

    @pytest.mark.asyncio
    async def test_returns_empty_on_batch_exhausted(self) -> None:
        batch_service = AsyncMock()
        batch_service.get_batch.side_effect = BatchExhaustedError()
        dialog_manager = AsyncMock()

        result = await batch_list_getter(
            dialog_manager=dialog_manager,
            batch_service=batch_service,
        )

        assert result["contacts"] == []
        assert result["count"] == 0
        assert result["is_empty"] is True


class TestOnContactSelected:
    @pytest.mark.asyncio
    async def test_stores_contact_id_and_switches(self) -> None:
        callback = AsyncMock()
        widget = AsyncMock()
        dialog_manager = AsyncMock()
        dialog_manager.dialog_data = {}

        await on_contact_selected(callback, widget, dialog_manager, "42")

        assert dialog_manager.dialog_data["contact_id"] == 42
        dialog_manager.switch_to.assert_awaited_once()
```

**Step 2: Run test to verify it fails**

Run: `pytest tests/dialogs/test_batch_list.py -v`
Expected: FAIL — `ModuleNotFoundError`

**Step 3: Write minimal implementation**

```python
# call_bot/dialogs/__init__.py
# (empty)

# call_bot/dialogs/manager/__init__.py
# (empty — will be filled in Task 6)

# call_bot/dialogs/manager/windows/__init__.py
# (empty)

# call_bot/dialogs/manager/windows/batch_list.py
"""Batch list window — shows up to 10 contacts for the manager."""

from aiogram.types import CallbackQuery
from aiogram_dialog import DialogManager
from aiogram_dialog.widgets.kbd import Select
from aiogram_dialog.widgets.text import Const, Format
from dishka.integrations.aiogram_dialog import FromDishka, inject

from call_bot.errors import BatchExhaustedError
from call_bot.services.batch_service import BatchService
from call_bot.states.manager import ManagerSG


@inject
async def batch_list_getter(
    dialog_manager: DialogManager,
    batch_service: FromDishka[BatchService],
    **_kwargs: object,
) -> dict[str, object]:
    """Load batch of contacts for the list window."""
    try:
        contacts = await batch_service.get_batch()
    except BatchExhaustedError:
        return {"contacts": [], "count": 0, "is_empty": True}
    items = [
        {"id": c.id, "display": c.name if c.name else c.phone}
        for c in contacts
    ]
    return {"contacts": items, "count": len(items), "is_empty": False}


async def on_contact_selected(
    _callback: CallbackQuery,
    _widget: Select[dict[str, object]],
    dialog_manager: DialogManager,
    item_id: str,
) -> None:
    """Store selected contact_id and switch to contact card."""
    dialog_manager.dialog_data["contact_id"] = int(item_id)
    await dialog_manager.switch_to(ManagerSG.contact_card)


batch_list_select = Select(
    text=Format("{item[display]}"),
    id="contact_select",
    item_id_getter=lambda item: str(item["id"]),
    items="contacts",
    on_click=on_contact_selected,
)

BATCH_LIST_EMPTY_TEXT = Const("Нет контактов для обзвона. Все контакты обработаны!")
BATCH_LIST_HEADER = Format("Контакты для обзвона ({count}):")
```

**Step 4: Run test to verify it passes**

Run: `pytest tests/dialogs/test_batch_list.py -v`
Expected: 4 PASSED

**Step 5: Commit**

```
feat: add batch list getter, on_click, and widgets
```

---

### Task 4: Contact Card Window

**Files:**
- Create: `call_bot/dialogs/manager/windows/contact_card.py`
- Test: `tests/dialogs/test_contact_card.py`

**Context:**
- Getter reads `contact_id` from `dialog_manager.dialog_data`, calls `ContactReader.get_by_id()`.
- Returns dict with all Contact fields for `Format` and `Url` widgets.
- `Url` widget renders `tel:{phone}` link.
- "Result" button switches to `call_result` window.
- "Back" button switches back to `batch_list`.
- DI: getter needs `ContactReader` (not the service, since it's a simple read-by-id).

**Step 1: Write the failing test for the getter**

```python
# tests/dialogs/test_contact_card.py
"""Tests for contact card window getter."""

from datetime import UTC, datetime
from unittest.mock import AsyncMock

import pytest

from call_bot.dialogs.manager.windows.contact_card import contact_card_getter
from call_bot.models.contact import Contact


def _make_contact(**overrides: object) -> Contact:
    now = datetime.now(UTC)
    defaults: dict[str, object] = {
        "id": 42,
        "phone": "+79001234567",
        "name": "Anna",
        "city": "Moscow",
        "age": 28,
        "height": 170,
        "weight": 60,
        "children_count": 1,
        "has_cesarean": False,
        "blood_type": "II+",
        "created_at": now,
        "updated_at": now,
    }
    defaults.update(overrides)
    return Contact.model_validate(defaults)


class TestContactCardGetter:
    @pytest.mark.asyncio
    async def test_returns_contact_fields(self) -> None:
        reader = AsyncMock()
        reader.get_by_id.return_value = _make_contact()
        dialog_manager = AsyncMock()
        dialog_manager.dialog_data = {"contact_id": 42}

        result = await contact_card_getter(
            dialog_manager=dialog_manager,
            reader=reader,
        )

        assert result["phone"] == "+79001234567"
        assert result["name"] == "Anna"
        assert result["city"] == "Moscow"
        assert result["age"] == 28
        assert result["contact_id"] == 42
        reader.get_by_id.assert_awaited_once_with(42)

    @pytest.mark.asyncio
    async def test_builds_card_text_with_all_fields(self) -> None:
        reader = AsyncMock()
        reader.get_by_id.return_value = _make_contact()
        dialog_manager = AsyncMock()
        dialog_manager.dialog_data = {"contact_id": 42}

        result = await contact_card_getter(
            dialog_manager=dialog_manager,
            reader=reader,
        )

        assert "card_text" in result
        assert "+79001234567" in result["card_text"]
        assert "Anna" in result["card_text"]

    @pytest.mark.asyncio
    async def test_builds_card_text_minimal(self) -> None:
        reader = AsyncMock()
        reader.get_by_id.return_value = _make_contact(
            name=None, city=None, age=None, height=None,
            weight=None, children_count=None, has_cesarean=None,
            blood_type=None,
        )
        dialog_manager = AsyncMock()
        dialog_manager.dialog_data = {"contact_id": 42}

        result = await contact_card_getter(
            dialog_manager=dialog_manager,
            reader=reader,
        )

        assert "+79001234567" in result["card_text"]
```

**Step 2: Run test to verify it fails**

Run: `pytest tests/dialogs/test_contact_card.py -v`
Expected: FAIL — `ModuleNotFoundError`

**Step 3: Write minimal implementation**

```python
# call_bot/dialogs/manager/windows/contact_card.py
"""Contact card window — shows contact details with call link."""

from aiogram_dialog import DialogManager
from aiogram_dialog.widgets.kbd import Button, SwitchTo, Url
from aiogram_dialog.widgets.text import Const, Format
from dishka.integrations.aiogram_dialog import FromDishka, inject

from call_bot.services.protocols import ContactReader
from call_bot.states.manager import ManagerSG
from call_bot.templates.messages import ManagerTemplates


@inject
async def contact_card_getter(
    dialog_manager: DialogManager,
    reader: FromDishka[ContactReader],
    **_kwargs: object,
) -> dict[str, object]:
    """Load contact by id from dialog_data."""
    contact_id: int = dialog_manager.dialog_data["contact_id"]
    contact = await reader.get_by_id(contact_id)
    card_text = ManagerTemplates.contact_card(
        phone=contact.phone,
        name=contact.name,
        city=contact.city,
        age=contact.age,
        height=contact.height,
        weight=contact.weight,
        children_count=contact.children_count,
        has_cesarean=contact.has_cesarean,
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


CALL_BUTTON = Url(
    text=Const("📞 Позвонить"),
    url=Format("tel:{phone}"),
)

RESULT_BUTTON = SwitchTo(
    text=Const("✍️ Результат"),
    id="to_result",
    state=ManagerSG.call_result,
)

BACK_BUTTON = SwitchTo(
    text=Const("◀️ К списку"),
    id="to_batch_list",
    state=ManagerSG.batch_list,
)
```

**Step 4: Run test to verify it passes**

Run: `pytest tests/dialogs/test_contact_card.py -v`
Expected: 3 PASSED

**Step 5: Commit**

```
feat: add contact card getter and widgets (call link, result, back)
```

---

### Task 5: Call Result Window

**Files:**
- Create: `call_bot/dialogs/manager/windows/call_result.py`
- Test: `tests/dialogs/test_call_result.py`

**Context:**
- Two buttons: "Дозвонилась" (reached=True), "Не дозвонилась" (reached=False).
- `on_click` reads `contact_id` from `dialog_data`, calls `CallResultService.record()`, switches back to `batch_list`.
- DI: on_click needs `CallResultService`.

**Step 1: Write the failing test**

```python
# tests/dialogs/test_call_result.py
"""Tests for call result window on_click handlers."""

from unittest.mock import AsyncMock

import pytest

from call_bot.dialogs.manager.windows.call_result import (
    on_not_reached,
    on_reached,
)
from call_bot.services.results import CallResult


class TestOnReached:
    @pytest.mark.asyncio
    async def test_records_reached_and_switches_back(self) -> None:
        call_result_service = AsyncMock()
        call_result_service.record.return_value = CallResult(
            contact_id=42, status="called"
        )
        callback = AsyncMock()
        widget = AsyncMock()
        dialog_manager = AsyncMock()
        dialog_manager.dialog_data = {"contact_id": 42}

        await on_reached(
            callback, widget, dialog_manager,
            call_result_service=call_result_service,
        )

        call_result_service.record.assert_awaited_once_with(
            contact_id=42, reached=True
        )
        dialog_manager.switch_to.assert_awaited_once()


class TestOnNotReached:
    @pytest.mark.asyncio
    async def test_records_not_reached_and_switches_back(self) -> None:
        call_result_service = AsyncMock()
        call_result_service.record.return_value = CallResult(
            contact_id=42, status="not_reached"
        )
        callback = AsyncMock()
        widget = AsyncMock()
        dialog_manager = AsyncMock()
        dialog_manager.dialog_data = {"contact_id": 42}

        await on_not_reached(
            callback, widget, dialog_manager,
            call_result_service=call_result_service,
        )

        call_result_service.record.assert_awaited_once_with(
            contact_id=42, reached=False
        )
        dialog_manager.switch_to.assert_awaited_once()
```

**Step 2: Run test to verify it fails**

Run: `pytest tests/dialogs/test_call_result.py -v`
Expected: FAIL — `ModuleNotFoundError`

**Step 3: Write minimal implementation**

```python
# call_bot/dialogs/manager/windows/call_result.py
"""Call result window — reached / not reached buttons."""

from aiogram.types import CallbackQuery
from aiogram_dialog import DialogManager
from aiogram_dialog.widgets.kbd import Button
from aiogram_dialog.widgets.text import Const
from dishka.integrations.aiogram_dialog import FromDishka, inject

from call_bot.services.call_result_service import CallResultService
from call_bot.states.manager import ManagerSG


@inject
async def on_reached(
    _callback: CallbackQuery,
    _widget: Button,
    dialog_manager: DialogManager,
    call_result_service: FromDishka[CallResultService],
) -> None:
    """Record that the contact was reached, switch back to list."""
    contact_id: int = dialog_manager.dialog_data["contact_id"]
    await call_result_service.record(contact_id=contact_id, reached=True)
    await dialog_manager.switch_to(ManagerSG.batch_list)


@inject
async def on_not_reached(
    _callback: CallbackQuery,
    _widget: Button,
    dialog_manager: DialogManager,
    call_result_service: FromDishka[CallResultService],
) -> None:
    """Record that the contact was not reached, switch back to list."""
    contact_id: int = dialog_manager.dialog_data["contact_id"]
    await call_result_service.record(contact_id=contact_id, reached=False)
    await dialog_manager.switch_to(ManagerSG.batch_list)


REACHED_BUTTON = Button(
    text=Const("✅ Дозвонилась"),
    id="reached",
    on_click=on_reached,
)

NOT_REACHED_BUTTON = Button(
    text=Const("❌ Не дозвонилась"),
    id="not_reached",
    on_click=on_not_reached,
)

RESULT_HEADER = Const("Результат звонка:")
```

**Step 4: Run test to verify it passes**

Run: `pytest tests/dialogs/test_call_result.py -v`
Expected: 2 PASSED

**Step 5: Commit**

```
feat: add call result on_click handlers (reached/not reached)
```

---

### Task 6: Dialog Assembly

**Files:**
- Modify: `call_bot/dialogs/manager/__init__.py`
- Test: `tests/dialogs/test_manager_dialog.py`

**Context:**
- Wire three Windows into a single Dialog.
- Each Window: widgets + getter + state.
- Batch list: shows `Const` header when not empty, `Const` empty text when empty (use `when` parameter on widgets), Select for contacts.
- Contact card: `Format` for card_text, Url for call, SwitchTo for result, SwitchTo for back.
- Call result: `Const` header, two Buttons (reached/not reached).

**Step 1: Write the failing test**

```python
# tests/dialogs/test_manager_dialog.py
"""Tests for manager dialog assembly."""

from aiogram_dialog import Dialog, Window

from call_bot.dialogs.manager import manager_dialog
from call_bot.states.manager import ManagerSG


class TestManagerDialog:
    def test_is_dialog(self) -> None:
        assert isinstance(manager_dialog, Dialog)

    def test_has_three_windows(self) -> None:
        # Dialog stores windows internally
        assert len(manager_dialog.windows) == 3

    def test_windows_have_correct_states(self) -> None:
        states = {w.get_state() for w in manager_dialog.windows.values()}
        expected = {ManagerSG.batch_list, ManagerSG.contact_card, ManagerSG.call_result}
        assert states == expected
```

**Step 2: Run test to verify it fails**

Run: `pytest tests/dialogs/test_manager_dialog.py -v`
Expected: FAIL — `ImportError: cannot import name 'manager_dialog'`

**Step 3: Write minimal implementation**

```python
# call_bot/dialogs/manager/__init__.py
"""Manager dialog — three-window flow for contact calling."""

from aiogram_dialog import Dialog, Window
from aiogram_dialog.widgets.text import Const, Format

from call_bot.dialogs.manager.windows.batch_list import (
    batch_list_getter,
    batch_list_select,
)
from call_bot.dialogs.manager.windows.call_result import (
    NOT_REACHED_BUTTON,
    REACHED_BUTTON,
    RESULT_HEADER,
)
from call_bot.dialogs.manager.windows.contact_card import (
    BACK_BUTTON,
    CALL_BUTTON,
    RESULT_BUTTON,
    contact_card_getter,
)
from call_bot.states.manager import ManagerSG

manager_dialog = Dialog(
    Window(
        Format("Контакты для обзвона ({count}):", when="contacts"),
        Const(
            "Нет контактов для обзвона. Все контакты обработаны!",
            when="is_empty",
        ),
        batch_list_select,
        getter=batch_list_getter,
        state=ManagerSG.batch_list,
    ),
    Window(
        Format("{card_text}"),
        CALL_BUTTON,
        RESULT_BUTTON,
        BACK_BUTTON,
        getter=contact_card_getter,
        state=ManagerSG.contact_card,
    ),
    Window(
        RESULT_HEADER,
        REACHED_BUTTON,
        NOT_REACHED_BUTTON,
        state=ManagerSG.call_result,
    ),
)
```

**Step 4: Run test to verify it passes**

Run: `pytest tests/dialogs/test_manager_dialog.py -v`
Expected: 3 PASSED

**Step 5: Commit**

```
feat: assemble manager dialog (3 windows wired together)
```

---

### Task 7: /start Handler

**Files:**
- Create: `call_bot/handlers/__init__.py`
- Create: `call_bot/handlers/manager/__init__.py`
- Create: `call_bot/handlers/manager/start.py`
- Test: `tests/handlers/__init__.py`
- Test: `tests/handlers/test_start.py`

**Context:**
- `/start` command launches the manager dialog.
- Uses `dialog_manager.start(ManagerSG.batch_list)` from aiogram-dialog.
- Handler registered on a Router with filter for manager_ids.
- Testing: use `MockTelegramBot` with `Dispatcher` + `MemoryStorage` + `setup_dialogs`.
- DI: need `MockHolder` + `TestProvider` pattern for Dishka in tests.

**Step 1: Write the failing test**

```python
# tests/handlers/__init__.py
# (empty)

# tests/handlers/test_start.py
"""Tests for /start handler — launches manager dialog."""

from unittest.mock import AsyncMock

import pytest
from aiogram import Dispatcher
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram_dialog import setup_dialogs
from dishka import Provider, Scope, make_async_container, provide
from dishka.integrations.aiogram import setup_dishka

from call_bot.dialogs.manager import manager_dialog
from call_bot.handlers.manager.start import manager_router
from call_bot.services.batch_service import BatchService
from call_bot.services.call_result_service import CallResultService
from call_bot.services.protocols import ContactReader
from tests.mock_server import MockTelegramBot


class MockHolder:
    """Holds all mock dependencies for handler tests."""

    def __init__(self) -> None:
        self.batch_service = AsyncMock(spec=BatchService)
        self.call_result_service = AsyncMock(spec=CallResultService)
        self.contact_reader = AsyncMock(spec=ContactReader)


class TestProvider(Provider):
    """Test DI provider that returns mocks from MockHolder."""

    scope = Scope.REQUEST

    def __init__(self, holder: MockHolder) -> None:
        super().__init__()
        self._holder = holder

    @provide
    def batch_service(self) -> BatchService:
        return self._holder.batch_service  # type: ignore[return-value]

    @provide
    def call_result_service(self) -> CallResultService:
        return self._holder.call_result_service  # type: ignore[return-value]

    @provide
    def contact_reader(self) -> ContactReader:
        return self._holder.contact_reader  # type: ignore[return-value]


def _make_contact_dict(contact_id: int, phone: str, name: str) -> dict[str, object]:
    """Create a minimal contact dict for mock return values."""
    from datetime import UTC, datetime
    from call_bot.models.contact import Contact

    now = datetime.now(UTC)
    return Contact(
        id=contact_id, phone=phone, name=name, created_at=now, updated_at=now,
    )


@pytest.fixture
def holder() -> MockHolder:
    return MockHolder()


@pytest.fixture
def dp(holder: MockHolder) -> Dispatcher:
    """Create dispatcher with dialog, router, and test DI."""
    dp = Dispatcher(storage=MemoryStorage())
    dp.include_router(manager_dialog)
    dp.include_router(manager_router)
    setup_dialogs(dp)
    container = make_async_container(TestProvider(holder))
    setup_dishka(container=container, router=dp, auto_inject=True)
    return dp


class TestStartHandler:
    @pytest.mark.asyncio
    async def test_start_sends_batch_list(self, dp: Dispatcher, holder: MockHolder) -> None:
        holder.batch_service.get_batch.return_value = [
            _make_contact_dict(1, "+79001111111", "Anna"),
            _make_contact_dict(2, "+79002222222", "Maria"),
        ]

        async with MockTelegramBot(dp) as bot:
            await bot.send_message("/start")

            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            assert "Контакты для обзвона" in last.text

    @pytest.mark.asyncio
    async def test_start_shows_empty_when_no_contacts(
        self, dp: Dispatcher, holder: MockHolder,
    ) -> None:
        from call_bot.errors import BatchExhaustedError

        holder.batch_service.get_batch.side_effect = BatchExhaustedError()

        async with MockTelegramBot(dp) as bot:
            await bot.send_message("/start")

            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            assert "Нет контактов" in last.text
```

**Step 2: Run test to verify it fails**

Run: `pytest tests/handlers/test_start.py -v`
Expected: FAIL — `ModuleNotFoundError`

**Step 3: Write minimal implementation**

```python
# call_bot/handlers/__init__.py
# (empty)

# call_bot/handlers/manager/__init__.py
# (empty)

# call_bot/handlers/manager/start.py
"""Manager /start handler — launches the manager dialog."""

from aiogram import Router
from aiogram.filters import CommandStart
from aiogram.types import Message
from aiogram_dialog import DialogManager, StartMode

from call_bot.states.manager import ManagerSG

manager_router = Router(name="manager")


@manager_router.message(CommandStart())
async def cmd_start(message: Message, dialog_manager: DialogManager) -> None:
    """Launch the manager dialog on /start."""
    await dialog_manager.start(ManagerSG.batch_list, mode=StartMode.RESET_STACK)
```

**Step 4: Run test to verify it passes**

Run: `pytest tests/handlers/test_start.py -v`
Expected: 2 PASSED

**Step 5: Commit**

```
feat: add /start handler that launches manager dialog
```

---

### Task 8: Lint, Test, Quality, Audit

**This is the post-work verification sequence from CLAUDE.md.**

**Step 1: /lint**

Run: `ruff check call_bot/ tests/ --fix && ruff format call_bot/ tests/ && mypy call_bot/`
Expected: all clean

**Step 2: /test**

Run: `pytest tests/ -v`
Expected: all tests pass (215 existing + ~24 new ≈ 239)

**Step 3: /test-quality**

Run hypothesis property-based tests, then mutmut on new code.

**Step 4: /audit**

Run complexity, dead code, security, typing checks.

**Step 5: /commit**

Final commit with any fixes from steps 1-4.

**Step 6: /progress**

Update PROGRESS.md with Phase 5 details.

---

## Summary

| Task | Files Created | Tests |
|------|--------------|-------|
| 1. States | `states/manager.py` | 5 |
| 2. Templates | `templates/messages.py` | 10 |
| 3. Batch List | `dialogs/manager/windows/batch_list.py` | 4 |
| 4. Contact Card | `dialogs/manager/windows/contact_card.py` | 3 |
| 5. Call Result | `dialogs/manager/windows/call_result.py` | 2 |
| 6. Dialog Assembly | `dialogs/manager/__init__.py` | 3 |
| 7. /start Handler | `handlers/manager/start.py` | 2 |
| 8. Post-work | — | verify all |
| **Total** | **7 production files** | **~29 new tests** |

## Key Decisions

1. **Getter catches `BatchExhaustedError`** — returns empty state instead of letting it propagate. This is a presentation concern (showing "no contacts" UI), not a service error.
2. **`card_text` built in getter via `ManagerTemplates`** — single `Format("{card_text}")` in the Window, not multiple `Format` lines. Keeps the Window declaration clean.
3. **`ContactReader` injected directly in card getter** — no need for a service wrapper around a simple `get_by_id`. `BatchService` is used in the list getter because it has business logic (BATCH_SIZE, error raising).
4. **`when` parameter on widgets** — `when="contacts"` shows header only when contacts exist, `when="is_empty"` shows empty message otherwise. This is idiomatic aiogram-dialog.
5. **No manager_id filter in Phase 5** — that's Phase 6 (admin handlers). MVP: any user can `/start`. Filter added later.
6. **`dishka.integrations.aiogram_dialog`** — getters and on_click use `FromDishka` + `@inject` from this module (NOT from `dishka.integrations.aiogram`). Plain handlers use the aiogram integration.
