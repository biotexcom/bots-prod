# Phase 19: Circular Batch — Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Replace linear status-based batch delivery with circular cursor-based batch stored in FSM (Redis), with manager spread and batch lock.

**Architecture:** BatchService becomes stateless with cursor input. Batch data lives in `dialog_data` (Redis via aiogram FSM). call_result handlers write to FSM instead of DB. CallResultService/CallResultProvider deleted.

**Tech Stack:** Python 3.13+, aiogram + aiogram-dialog, Dishka DI, Supabase (PostgREST), Redis (FSM storage), pytest-asyncio, structlog.

---

### Task 1: Add new methods to ContactReader protocol + ContactRepository

**Files:**
- Modify: `call_bot/services/protocols.py`
- Modify: `call_bot/repositories/contact_repo.py`
- Test: `tests/services/test_protocols.py`
- Test: `tests/repositories/test_contact_repo_unit.py`

**Step 1: Write failing tests for new protocol methods**

Add to `tests/services/test_protocols.py`:

```python
class TestContactReaderProtocol:
    def test_get_batch_after_is_protocol_method(self) -> None:
        assert hasattr(ContactReader, "get_batch_after")

    def test_count_all_is_protocol_method(self) -> None:
        assert hasattr(ContactReader, "count_all")

    def test_get_id_at_offset_is_protocol_method(self) -> None:
        assert hasattr(ContactReader, "get_id_at_offset")
```

Add to `tests/repositories/test_contact_repo_unit.py`:

```python
class TestGetBatchAfter:
    @pytest.mark.asyncio
    async def test_returns_contacts_after_cursor(self) -> None:
        client = AsyncMock()
        table = _mock_table(client)
        table.gt.return_value = table
        table.order.return_value = table
        table.limit.return_value = table
        table.execute.return_value = MagicMock(data=[
            {"id": 11, "phone": "+79001111111", "created_at": "2026-01-01T00:00:00+00:00", "updated_at": "2026-01-01T00:00:00+00:00"},
        ])
        repo = ContactRepository(client)

        result = await repo.get_batch_after(after_id=10, count=5)

        assert len(result) == 1
        assert result[0].id == 11
        table.gt.assert_called_once_with("id", 10)

    @pytest.mark.asyncio
    async def test_returns_empty_list_when_no_more(self) -> None:
        client = AsyncMock()
        table = _mock_table(client)
        table.gt.return_value = table
        table.order.return_value = table
        table.limit.return_value = table
        table.execute.return_value = MagicMock(data=[])
        repo = ContactRepository(client)

        result = await repo.get_batch_after(after_id=99999, count=5)

        assert result == []


class TestCountAll:
    @pytest.mark.asyncio
    async def test_returns_count(self) -> None:
        client = AsyncMock()
        table = _mock_table(client)
        table.select.return_value = table
        table.execute.return_value = MagicMock(count=42)
        repo = ContactRepository(client)

        result = await repo.count_all()

        assert result == 42

    @pytest.mark.asyncio
    async def test_returns_zero_when_empty(self) -> None:
        client = AsyncMock()
        table = _mock_table(client)
        table.select.return_value = table
        table.execute.return_value = MagicMock(count=0)
        repo = ContactRepository(client)

        result = await repo.count_all()

        assert result == 0


class TestGetIdAtOffset:
    @pytest.mark.asyncio
    async def test_returns_id_at_offset(self) -> None:
        client = AsyncMock()
        table = _mock_table(client)
        table.order.return_value = table
        table.range.return_value = table
        table.execute.return_value = MagicMock(data=[{"id": 500}])
        repo = ContactRepository(client)

        result = await repo.get_id_at_offset(offset=49)

        assert result == 500

    @pytest.mark.asyncio
    async def test_returns_zero_when_empty(self) -> None:
        client = AsyncMock()
        table = _mock_table(client)
        table.order.return_value = table
        table.range.return_value = table
        table.execute.return_value = MagicMock(data=[])
        repo = ContactRepository(client)

        result = await repo.get_id_at_offset(offset=99999)

        assert result == 0
```

**Step 2: Run tests to verify they fail**

Run: `pytest tests/services/test_protocols.py tests/repositories/test_contact_repo_unit.py -v -x`
Expected: FAIL — methods don't exist yet.

**Step 3: Add protocol methods to ContactReader**

In `call_bot/services/protocols.py`, add to `ContactReader`:

```python
async def get_batch_after(self, after_id: int, count: int) -> list[Contact]: ...

async def count_all(self) -> int: ...

async def get_id_at_offset(self, offset: int) -> int: ...
```

**Step 4: Implement in ContactRepository**

In `call_bot/repositories/contact_repo.py`, add:

```python
async def get_batch_after(self, after_id: int, count: int) -> list[Contact]:
    """Cursor-based batch: contacts with id > after_id, ordered by id."""
    response = (
        await self._table()
        .select("*")
        .gt("id", after_id)
        .order("id")
        .limit(count)
        .execute()
    )
    return [Contact.model_validate(row) for row in response.data]

async def count_all(self) -> int:
    """Count all contacts in the table."""
    response = await self._table().select("id", count="exact").execute()
    return response.count or 0

async def get_id_at_offset(self, offset: int) -> int:
    """Get contact ID at given offset (for trainee spread). Returns 0 if empty."""
    response = (
        await self._table()
        .select("id")
        .order("id")
        .range(offset, offset)
        .execute()
    )
    if not response.data:
        return 0
    return response.data[0]["id"]
```

**Step 5: Run tests to verify they pass**

Run: `pytest tests/services/test_protocols.py tests/repositories/test_contact_repo_unit.py -v`
Expected: PASS

**Step 6: Commit**

```bash
git add call_bot/services/protocols.py call_bot/repositories/contact_repo.py tests/services/test_protocols.py tests/repositories/test_contact_repo_unit.py
git commit -m "feat(phase19): add cursor-based batch methods to ContactReader/ContactRepository"
```

---

### Task 2: Rewrite BatchService — circular cursor + manager spread

**Files:**
- Modify: `call_bot/services/batch_service.py`
- Rewrite: `tests/services/test_batch_service.py`

**Step 1: Write failing tests for new BatchService**

Replace `tests/services/test_batch_service.py` entirely:

```python
"""Tests for BatchService — circular cursor + trainee spread."""

from datetime import UTC, datetime
from unittest.mock import AsyncMock

import pytest

from call_bot.errors import BatchExhaustedError
from call_bot.models.contact import Contact
from call_bot.services.batch_service import BatchService


def _make_contact(contact_id: int, phone: str) -> Contact:
    now = datetime.now(UTC)
    return Contact(id=contact_id, phone=phone, created_at=now, updated_at=now)


class TestGetBatch:
    @pytest.mark.asyncio
    async def test_returns_contacts_after_cursor(self) -> None:
        reader = AsyncMock()
        reader.get_batch_after.return_value = [
            _make_contact(11, "+79001111111"),
            _make_contact(12, "+79002222222"),
        ]
        service = BatchService(reader=reader)

        result = await service.get_batch(last_contact_id=10)

        assert len(result) == 2
        assert result[0].id == 11
        reader.get_batch_after.assert_awaited_once_with(after_id=10, count=10)

    @pytest.mark.asyncio
    async def test_starts_from_zero_when_no_cursor(self) -> None:
        reader = AsyncMock()
        reader.get_batch_after.return_value = [_make_contact(1, "+79001111111")]
        service = BatchService(reader=reader)

        await service.get_batch(last_contact_id=None)

        reader.get_batch_after.assert_awaited_once_with(after_id=0, count=10)

    @pytest.mark.asyncio
    async def test_wraps_around_when_cursor_at_end(self) -> None:
        reader = AsyncMock()
        reader.get_batch_after.side_effect = [
            [],  # cursor at end — no more contacts
            [_make_contact(1, "+79001111111")],  # wrap to beginning
        ]
        service = BatchService(reader=reader)

        result = await service.get_batch(last_contact_id=99999)

        assert len(result) == 1
        assert result[0].id == 1
        assert reader.get_batch_after.await_count == 2

    @pytest.mark.asyncio
    async def test_raises_exhausted_when_no_contacts_at_all(self) -> None:
        reader = AsyncMock()
        reader.get_batch_after.return_value = []
        service = BatchService(reader=reader)

        with pytest.raises(BatchExhaustedError):
            await service.get_batch(last_contact_id=None)

    @pytest.mark.asyncio
    async def test_raises_exhausted_on_wrap_when_still_empty(self) -> None:
        reader = AsyncMock()
        reader.get_batch_after.return_value = []
        service = BatchService(reader=reader)

        with pytest.raises(BatchExhaustedError):
            await service.get_batch(last_contact_id=100)


class TestCalcStartPosition:
    @pytest.mark.asyncio
    async def test_first_manager_starts_at_zero(self) -> None:
        reader = AsyncMock()
        reader.count_all.return_value = 1000
        reader.get_id_at_offset.return_value = 1
        service = BatchService(reader=reader)

        result = await service.calc_start_position(manager_index=0, manager_count=3)

        reader.get_id_at_offset.assert_awaited_once_with(0)
        assert result == 1

    @pytest.mark.asyncio
    async def test_second_manager_starts_at_third(self) -> None:
        reader = AsyncMock()
        reader.count_all.return_value = 900
        reader.get_id_at_offset.return_value = 301
        service = BatchService(reader=reader)

        result = await service.calc_start_position(manager_index=1, manager_count=3)

        reader.get_id_at_offset.assert_awaited_once_with(300)
        assert result == 301

    @pytest.mark.asyncio
    async def test_returns_zero_when_no_contacts(self) -> None:
        reader = AsyncMock()
        reader.count_all.return_value = 0
        service = BatchService(reader=reader)

        result = await service.calc_start_position(manager_index=0, manager_count=3)

        assert result == 0
        reader.get_id_at_offset.assert_not_awaited()
```

**Step 2: Run tests to verify they fail**

Run: `pytest tests/services/test_batch_service.py -v -x`
Expected: FAIL — `get_batch()` signature changed.

**Step 3: Rewrite BatchService**

Replace `call_bot/services/batch_service.py`:

```python
"""Batch service -- circular cursor-based contact delivery."""

import structlog

from call_bot.common.constants import BATCH_SIZE
from call_bot.errors import BatchExhaustedError
from call_bot.models.contact import Contact
from call_bot.services.protocols import ContactReader

logger = structlog.get_logger(__name__)


class BatchService:
    """Delivers circular batches of contacts using cursor pagination."""

    __slots__ = ("_reader",)

    def __init__(self, reader: ContactReader) -> None:
        self._reader = reader

    async def get_batch(self, last_contact_id: int | None) -> list[Contact]:
        """Get next batch starting after cursor. Wraps around at end.

        Args:
            last_contact_id: Cursor — ID of last contact from previous batch.
                None for first request (starts from beginning).

        Raises:
            BatchExhaustedError: No contacts in the database at all.
        """
        after_id = last_contact_id or 0
        contacts = await self._reader.get_batch_after(
            after_id=after_id, count=BATCH_SIZE,
        )
        # Wrap around: cursor reached the end → start from beginning
        if not contacts and last_contact_id:
            contacts = await self._reader.get_batch_after(
                after_id=0, count=BATCH_SIZE,
            )
        if not contacts:
            logger.warning("batch_exhausted")
            raise BatchExhaustedError
        logger.info("batch_delivered", count=len(contacts), after_id=after_id)
        return contacts

    async def calc_start_position(
        self,
        manager_index: int,
        manager_count: int,
    ) -> int:
        """Calculate starting contact_id for trainee spread.

        Distributes managers evenly across the contact pool.
        """
        total = await self._reader.count_all()
        if total == 0:
            return 0
        offset = (total // manager_count) * manager_index
        start_id = await self._reader.get_id_at_offset(offset)
        logger.info(
            "start_position_calculated",
            manager_index=manager_index,
            manager_count=manager_count,
            offset=offset,
            start_id=start_id,
        )
        return start_id
```

**Step 4: Run tests to verify they pass**

Run: `pytest tests/services/test_batch_service.py -v`
Expected: PASS

**Step 5: Commit**

```bash
git add call_bot/services/batch_service.py tests/services/test_batch_service.py
git commit -m "feat(phase19): rewrite BatchService with circular cursor + manager spread"
```

---

### Task 3: Add new templates to ManagerTemplates

**Files:**
- Modify: `call_bot/features/manager/templates.py`
- Modify: `tests/features/manager/test_templates.py`

**Step 1: Write failing tests**

Add to `tests/features/manager/test_templates.py`:

```python
class TestStatusIcon:
    def test_none_returns_white_square(self) -> None:
        assert ManagerTemplates.status_icon(None) == "⬜"

    def test_reached_returns_check(self) -> None:
        assert ManagerTemplates.status_icon("reached") == "✅"

    def test_not_reached_returns_cross(self) -> None:
        assert ManagerTemplates.status_icon("not_reached") == "❌"

    def test_unknown_returns_cross(self) -> None:
        assert ManagerTemplates.status_icon("something_else") == "❌"


class TestBtnNewBatch:
    def test_returns_string(self) -> None:
        result = ManagerTemplates.btn_new_batch()
        assert isinstance(result, str)
        assert len(result) > 0
```

**Step 2: Run tests to verify they fail**

Run: `pytest tests/features/manager/test_templates.py::TestStatusIcon tests/features/manager/test_templates.py::TestBtnNewBatch -v -x`
Expected: FAIL — methods don't exist.

**Step 3: Add methods to ManagerTemplates**

In `call_bot/features/manager/templates.py`, add after `btn_not_reached()`:

```python
    # --- Dialog: status icons ---

    @staticmethod
    def status_icon(call_state: str | None) -> str:
        if call_state is None:
            return "⬜"
        if call_state == "reached":
            return "✅"
        return "❌"

    # --- Dialog: new batch ---

    @staticmethod
    def btn_new_batch() -> str:
        return _t(
            ru="🔄 Новый список",
            uz="🔄 Yangi ro'yxat",
        )
```

**Step 4: Run tests to verify they pass**

Run: `pytest tests/features/manager/test_templates.py -v`
Expected: PASS

**Step 5: Commit**

```bash
git add call_bot/features/trainee/templates.py tests/features/trainee/test_templates.py
git commit -m "feat(phase19): add status_icon and btn_new_batch templates"
```

---

### Task 4: Rewrite batch_list getter — FSM-based + status icons

**Files:**
- Modify: `call_bot/features/manager/dialog/windows/batch_list.py`
- Rewrite: `tests/features/test_batch_list.py`

**Step 1: Write failing tests for new getter**

Replace `tests/features/test_batch_list.py`:

```python
"""Tests for batch list window — FSM-based getter + on_click handlers."""

from datetime import UTC, datetime
from typing import Any
from unittest.mock import AsyncMock

import pytest

from call_bot.features.trainee.dialog.windows.batch_list import (
    batch_list_getter_impl,
    on_contact_selected,
    on_new_batch_impl,
)
from call_bot.models.contact import Contact
from call_bot.models.enums import ManagerRole
from call_bot.models.manager import Manager


def _make_contact(contact_id: int, phone: str, name: str | None = None) -> Contact:
    now = datetime.now(UTC)
    return Contact(id=contact_id, phone=phone, name=name, created_at=now, updated_at=now)


def _make_manager(manager_id: int = 1, telegram_id: int = 111) -> Manager:
    return Manager(
        id=manager_id, telegram_id=telegram_id, name="Test",
        role=ManagerRole.MANAGER, is_active=True,
        created_at=datetime(2026, 1, 1, tzinfo=UTC),
    )


class TestBatchListGetterFirstLoad:
    """First load — no batch in dialog_data, must fetch from DB."""

    @pytest.mark.asyncio
    async def test_fetches_batch_and_stores_in_dialog_data(self) -> None:
        batch_service = AsyncMock()
        batch_service.get_batch.return_value = [
            _make_contact(10, "+79001111111", "Anna"),
            _make_contact(11, "+79002222222", "Maria"),
        ]
        batch_service.calc_start_position.return_value = 0
        manager_reader = AsyncMock()
        manager_reader.get_active_by_role.return_value = [_make_manager(1), _make_manager(2, 222)]
        dialog_data: dict[str, Any] = {}

        result = await batch_list_getter_impl(
            batch_service=batch_service,
            manager_reader=manager_reader,
            manager=_make_manager(1),
            dialog_data=dialog_data,
        )

        assert result["count"] == 2
        assert result["is_empty"] is False
        assert dialog_data["batch"] is not None
        assert dialog_data["last_contact_id"] == 11

    @pytest.mark.asyncio
    async def test_calculates_start_position_for_manager(self) -> None:
        batch_service = AsyncMock()
        batch_service.get_batch.return_value = [_make_contact(501, "+79001111111")]
        batch_service.calc_start_position.return_value = 500
        managers = [_make_manager(1, 111), _make_manager(2, 222), _make_manager(3, 333)]
        manager_reader = AsyncMock()
        manager_reader.get_active_by_role.return_value = managers
        dialog_data: dict[str, Any] = {}

        await batch_list_getter_impl(
            batch_service=batch_service,
            manager_reader=manager_reader,
            manager=_make_manager(2, 222),
            dialog_data=dialog_data,
        )

        batch_service.calc_start_position.assert_awaited_once_with(
            manager_index=1, manager_count=3,
        )


class TestBatchListGetterFromFSM:
    """Subsequent loads — batch already in dialog_data."""

    @pytest.mark.asyncio
    async def test_reads_from_dialog_data(self) -> None:
        batch_service = AsyncMock()
        manager_reader = AsyncMock()
        dialog_data: dict[str, Any] = {
            "batch": [
                {"contact_id": 10, "call_state": None},
                {"contact_id": 11, "call_state": "reached"},
            ],
            "last_contact_id": 11,
        }

        result = await batch_list_getter_impl(
            batch_service=batch_service,
            manager_reader=manager_reader,
            manager=_make_manager(),
            dialog_data=dialog_data,
        )

        assert result["count"] == 2
        batch_service.get_batch.assert_not_awaited()

    @pytest.mark.asyncio
    async def test_shows_status_icons(self) -> None:
        dialog_data: dict[str, Any] = {
            "batch": [
                {"contact_id": 10, "call_state": None},
                {"contact_id": 11, "call_state": "reached"},
                {"contact_id": 12, "call_state": "not_reached"},
            ],
            "last_contact_id": 12,
        }

        result = await batch_list_getter_impl(
            batch_service=AsyncMock(),
            manager_reader=AsyncMock(),
            manager=_make_manager(),
            dialog_data=dialog_data,
        )

        displays = [c["display"] for c in result["contacts"]]
        assert "⬜" in displays[0]
        assert "✅" in displays[1]
        assert "❌" in displays[2]

    @pytest.mark.asyncio
    async def test_all_processed_true_when_all_have_state(self) -> None:
        dialog_data: dict[str, Any] = {
            "batch": [
                {"contact_id": 10, "call_state": "reached"},
                {"contact_id": 11, "call_state": "not_reached"},
            ],
            "last_contact_id": 11,
        }

        result = await batch_list_getter_impl(
            batch_service=AsyncMock(),
            manager_reader=AsyncMock(),
            manager=_make_manager(),
            dialog_data=dialog_data,
        )

        assert result["all_processed"] is True

    @pytest.mark.asyncio
    async def test_all_processed_false_when_some_pending(self) -> None:
        dialog_data: dict[str, Any] = {
            "batch": [
                {"contact_id": 10, "call_state": "reached"},
                {"contact_id": 11, "call_state": None},
            ],
            "last_contact_id": 11,
        }

        result = await batch_list_getter_impl(
            batch_service=AsyncMock(),
            manager_reader=AsyncMock(),
            manager=_make_manager(),
            dialog_data=dialog_data,
        )

        assert result["all_processed"] is False


class TestOnNewBatch:
    @pytest.mark.asyncio
    async def test_fetches_next_batch_and_updates_fsm(self) -> None:
        batch_service = AsyncMock()
        batch_service.get_batch.return_value = [
            _make_contact(21, "+79003333333"),
            _make_contact(22, "+79004444444"),
        ]
        dialog_data: dict[str, Any] = {
            "batch": [{"contact_id": 10, "call_state": "reached"}],
            "last_contact_id": 20,
        }

        await on_new_batch_impl(
            batch_service=batch_service,
            dialog_data=dialog_data,
        )

        assert len(dialog_data["batch"]) == 2
        assert dialog_data["batch"][0]["contact_id"] == 21
        assert dialog_data["batch"][0]["call_state"] is None
        assert dialog_data["last_contact_id"] == 22
        batch_service.get_batch.assert_awaited_once_with(last_contact_id=20)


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

**Step 2: Run tests to verify they fail**

Run: `pytest tests/features/test_batch_list.py -v -x`
Expected: FAIL — `batch_list_getter_impl` signature changed, `on_new_batch_impl` doesn't exist.

**Step 3: Rewrite batch_list.py**

Replace `call_bot/features/manager/dialog/windows/batch_list.py`:

```python
"""Batch list window -- shows contacts from FSM batch with status icons."""

from typing import Any

from aiogram.types import CallbackQuery
from aiogram_dialog import DialogManager
from aiogram_dialog.widgets.kbd import Button, Select
from aiogram_dialog.widgets.text import Const, Format
from dishka.integrations.aiogram_dialog import FromDishka, inject

from call_bot.features.trainee.states import ManagerSG
from call_bot.features.trainee.templates import ManagerTemplates
from call_bot.models.enums import ManagerRole
from call_bot.models.manager import Manager
from call_bot.services.batch_service import BatchService
from call_bot.services.protocols import ManagerReader


async def batch_list_getter_impl(
        *,
        batch_service: BatchService,
        manager_reader: ManagerReader,
        manager: Manager,
        dialog_data: dict[str, Any],
) -> dict[str, object]:
    """Load batch from FSM or fetch first batch from DB."""
    batch: list[dict[str, Any]] | None = dialog_data.get("batch")

    if batch is None:
        managers = await manager_reader.get_active_by_role(ManagerRole.MANAGER)
        managers_sorted = sorted(managers, key=lambda m: m.id)
        manager_index = next(
            (i for i, m in enumerate(managers_sorted) if m.id == manager.id), 0,
        )
        start_id = await batch_service.calc_start_position(
            manager_index=manager_index,
            manager_count=len(managers_sorted),
        )
        contacts = await batch_service.get_batch(last_contact_id=start_id)
        batch = [{"contact_id": c.id, "call_state": None} for c in contacts]
        dialog_data["batch"] = batch
        dialog_data["last_contact_id"] = contacts[-1].id

    items = [
        {
            "id": entry["contact_id"],
            "display": f"{ManagerTemplates.status_icon(entry['call_state'])} {i}",
        }
        for i, entry in enumerate(batch, 1)
    ]
    all_processed = all(e["call_state"] is not None for e in batch)
    return {
        "contacts": items,
        "count": len(items),
        "is_empty": False,
        "all_processed": all_processed,
        "batch_header": ManagerTemplates.batch_header(count=len(items)),
    }


@inject
async def batch_list_getter(
        batch_service: FromDishka[BatchService],
        manager_reader: FromDishka[ManagerReader],
        dialog_manager: DialogManager,
        **_kwargs: object,
) -> dict[str, object]:
    """DI-wired getter for aiogram-dialog Window."""
    manager: Manager = dialog_manager.middleware_data["trainee"]
    return await batch_list_getter_impl(
        batch_service=batch_service,
        manager_reader=manager_reader,
        manager=manager,
        dialog_data=dialog_manager.dialog_data,
    )


async def on_contact_selected(
        _callback: CallbackQuery,
        _widget: Select[dict[str, object]],
        dialog_manager: DialogManager,
        item_id: str,
) -> None:
    """Store selected contact_id and switch to contact card."""
    dialog_manager.dialog_data["contact_id"] = int(item_id)
    await dialog_manager.switch_to(ManagerSG.contact_card)


async def on_new_batch_impl(
        *,
        batch_service: BatchService,
        dialog_data: dict[str, Any],
) -> None:
    """Fetch next circular batch and update FSM."""
    last_id: int = dialog_data["last_contact_id"]
    contacts = await batch_service.get_batch(last_contact_id=last_id)
    dialog_data["batch"] = [
        {"contact_id": c.id, "call_state": None} for c in contacts
    ]
    dialog_data["last_contact_id"] = contacts[-1].id


@inject
async def on_new_batch(
        _callback: CallbackQuery,
        _widget: Button,
        dialog_manager: DialogManager,
        batch_service: FromDishka[BatchService],
) -> None:
    """DI-wired on_click for new batch button."""
    await on_new_batch_impl(
        batch_service=batch_service,
        dialog_data=dialog_manager.dialog_data,
    )


batch_list_select: Select[dict[str, object]] = Select(
    text=Format("{item[display]}"),
    id="contact_select",
    item_id_getter=lambda item: str(item["id"]),
    items="contacts",
    on_click=on_contact_selected,  # type: ignore[arg-type]
)

NEW_BATCH_BUTTON = Button(
    text=Const(ManagerTemplates.btn_new_batch()),
    id="new_batch",
    on_click=on_new_batch,
    when="all_processed",
)
```

**Step 4: Run tests to verify they pass**

Run: `pytest tests/features/test_batch_list.py -v`
Expected: PASS

**Step 5: Commit**

```bash
git add call_bot/features/trainee/dialog/windows/batch_list.py tests/features/test_batch_list.py
git commit -m "feat(phase19): rewrite batch_list getter to use FSM batch with status icons"
```

---

### Task 5: Rewrite call_result handlers — FSM instead of DB

**Files:**
- Modify: `call_bot/features/manager/dialog/windows/call_result.py`
- Rewrite: `tests/features/test_call_result.py`

**Step 1: Write failing tests**

Replace `tests/features/test_call_result.py`:

```python
"""Tests for call result — writes call_state to FSM batch."""

from typing import Any
from unittest.mock import AsyncMock

import pytest

from call_bot.features.trainee.dialog.windows.call_result import (
    on_not_reached_impl,
    on_reached_impl,
)


def _make_batch() -> list[dict[str, Any]]:
    return [
        {"contact_id": 10, "call_state": None},
        {"contact_id": 11, "call_state": None},
        {"contact_id": 12, "call_state": None},
    ]


class TestOnReached:
    @pytest.mark.asyncio
    async def test_sets_reached_in_fsm_batch(self) -> None:
        dialog_manager = AsyncMock()
        batch = _make_batch()
        dialog_manager.dialog_data = {"batch": batch, "contact_id": 11}

        await on_reached_impl(contact_id=11, dialog_manager=dialog_manager)

        assert batch[1]["call_state"] == "reached"
        dialog_manager.switch_to.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_does_not_affect_other_contacts(self) -> None:
        dialog_manager = AsyncMock()
        batch = _make_batch()
        dialog_manager.dialog_data = {"batch": batch}

        await on_reached_impl(contact_id=10, dialog_manager=dialog_manager)

        assert batch[0]["call_state"] == "reached"
        assert batch[1]["call_state"] is None
        assert batch[2]["call_state"] is None


class TestOnNotReached:
    @pytest.mark.asyncio
    async def test_sets_not_reached_in_fsm_batch(self) -> None:
        dialog_manager = AsyncMock()
        batch = _make_batch()
        dialog_manager.dialog_data = {"batch": batch, "contact_id": 12}

        await on_not_reached_impl(contact_id=12, dialog_manager=dialog_manager)

        assert batch[2]["call_state"] == "not_reached"
        dialog_manager.switch_to.assert_awaited_once()
```

**Step 2: Run tests to verify they fail**

Run: `pytest tests/features/test_call_result.py -v -x`
Expected: FAIL — old signature expects `call_result_service`.

**Step 3: Rewrite call_result.py**

Replace `call_bot/features/manager/dialog/windows/call_result.py`:

```python
"""Call result window -- reached / not reached buttons write to FSM batch."""

from typing import Any

from aiogram.types import CallbackQuery
from aiogram_dialog import DialogManager
from aiogram_dialog.widgets.kbd import Button
from aiogram_dialog.widgets.text import Const

from call_bot.features.trainee.states import ManagerSG
from call_bot.features.trainee.templates import ManagerTemplates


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

RESULT_HEADER = Const(ManagerTemplates.result_header())
```

**Step 4: Run tests to verify they pass**

Run: `pytest tests/features/test_call_result.py -v`
Expected: PASS

**Step 5: Commit**

```bash
git add call_bot/features/trainee/dialog/windows/call_result.py tests/features/test_call_result.py
git commit -m "feat(phase19): rewrite call_result to write FSM batch instead of DB"
```

---

### Task 6: Update dialog/__init__.py — add NEW_BATCH_BUTTON

**Files:**
- Modify: `call_bot/features/manager/dialog/__init__.py`

**Step 1: Update dialog factory**

In `call_bot/features/manager/dialog/__init__.py`, add `NEW_BATCH_BUTTON` import and widget:

```python
"""Manager dialog — three-window flow for contact calling."""

from aiogram_dialog import Dialog, Window
from aiogram_dialog.widgets.text import Format

from call_bot.features.trainee.dialog.windows.batch_list import (
    NEW_BATCH_BUTTON,
    batch_list_getter,
    batch_list_select,
)
from call_bot.features.trainee.dialog.windows.call_result import (
    NOT_REACHED_BUTTON,
    REACHED_BUTTON,
    RESULT_HEADER,
)
from call_bot.features.trainee.dialog.windows.contact_card import (
    BACK_BUTTON,
    CALL_BUTTON,
    RESULT_BUTTON,
    contact_card_getter,
)
from call_bot.features.trainee.states import ManagerSG


def create_dialog() -> Dialog:
    """Create the trainee dialog with 3 windows."""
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
        name="manager_dialog",
    )
```

**Step 2: Run existing dialog tests**

Run: `pytest tests/features/test_manager_dialog.py -v`
Expected: PASS

**Step 3: Commit**

```bash
git add call_bot/features/trainee/dialog/__init__.py
git commit -m "feat(phase19): add NEW_BATCH_BUTTON to batch_list window"
```

---

### Task 7: Delete CallResultService + CallResultProvider + CallResult

**Files:**
- Delete: `call_bot/services/call_result_service.py`
- Delete: `call_bot/providers/call_result.py`
- Modify: `call_bot/services/results.py` — remove `CallResult`
- Delete: `tests/services/test_call_result_service.py`
- Delete: `tests/services/test_results.py` (if only tests CallResult)
- Modify: `tests/features/test_start.py` — remove `CallResultService` from MockHolder

**Step 1: Check for remaining imports of deleted code**

Run: `grep -r "CallResultService\|call_result_service\|CallResult\b" call_bot/ tests/ --include="*.py" -l`

Fix every file that still imports these — the main ones:

In `tests/features/test_start.py`, remove from `MockHolder`:
- Remove `self.call_result_service = AsyncMock(spec=CallResultService)`
- Remove `CallResultService` import
- Remove `call_result_service` provider from `_MockProvider`

In `call_bot/services/results.py`, remove `CallResult` class (keep `ImportResult`).

**Step 2: Delete files**

```bash
rm call_bot/services/call_result_service.py
rm call_bot/providers/call_result.py
rm tests/services/test_call_result_service.py
```

**Step 3: Run full test suite**

Run: `pytest tests/ -v --timeout=60`
Expected: PASS — no broken imports.

**Step 4: Commit**

```bash
git add -A
git commit -m "refactor(phase19): delete CallResultService, CallResultProvider, CallResult"
```

---

### Task 8: Update test_start.py MockHolder for new BatchService signature

**Files:**
- Modify: `tests/features/test_start.py`

**Step 1: Update MockHolder and test expectations**

The `batch_service.get_batch` mock now needs `last_contact_id` param. Also need `manager_reader.get_active_by_role` to return a managers list (for start position calculation). Update:

```python
class MockHolder:
    def __init__(self) -> None:
        self.batch_service = AsyncMock(spec=BatchService)
        self.contact_reader = AsyncMock(spec=ContactReader)
        self.manager_reader = AsyncMock(spec=ManagerReader)
        self.manager_reader.get_by_telegram_id.return_value = _make_manager()
        self.manager_reader.get_active_by_role.return_value = [_make_manager()]
        self.batch_service.calc_start_position.return_value = 0
```

Remove `call_result_service` from `_MockProvider`:

```python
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
```

Update test setup — `get_batch` now takes `last_contact_id`:
```python
holder.batch_service.get_batch.return_value = [
    _make_contact(1, "+79001111111", "Anna"),
]
```
This already works since `AsyncMock` accepts any args. But verify test still checks the right output.

**Step 2: Run tests**

Run: `pytest tests/features/test_start.py -v`
Expected: PASS

**Step 3: Commit**

```bash
git add tests/features/test_start.py
git commit -m "test(phase19): update MockHolder for new BatchService signature"
```

---

### Task 9: Run full test suite + lint + type check

**Step 1: Run ruff lint**

Run: `ruff check call_bot/ tests/ --fix`
Expected: No errors (or fix any found).

**Step 2: Run mypy**

Run: `mypy call_bot/`
Expected: PASS

**Step 3: Run full test suite**

Run: `pytest tests/ -v --timeout=60`
Expected: All PASS

**Step 4: Fix any failures, then commit**

```bash
git add -A
git commit -m "chore(phase19): fix lint and type errors"
```

---

### Task 10: Update rules and architecture docs

**Files:**
- Modify: `.claude/rules/architecture.md` — update structure (remove call_result files)
- Modify: `.claude/rules/development-plan.md` — mark Phase 19 complete, update Phase 20

**Step 1: Update architecture.md**

Remove from structure:
- `services/call_result_service.py`
- `providers/call_result.py`

Update `batch_service.py` description:
- `batch_service.py` → `BatchService(ContactReader)` — `get_batch(last_contact_id)`, `calc_start_position()`

Update `call_result.py` description in `dialog/windows/`:
- `call_result.py` → on_click writes `call_state` to FSM batch (no DI, no service)

**Step 2: Update development-plan.md**

Mark Phase 19 as done with commit hash. Update Phase 20 description to reflect that call_result deletion moves there.

**Step 3: Commit**

```bash
git add .claude/rules/architecture.md .claude/rules/development-plan.md
git commit -m "docs(phase19): update architecture and development plan rules"
```
