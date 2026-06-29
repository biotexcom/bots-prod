# Phase 23: Protocols + TypedDict — type-safe boundaries

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** ISP-протоколы для всех сервисов и репозиториев, MessageTracker протоколы, BatchEntry TypedDict. Хендлеры зависят только от протоколов, не от конкретных классов.

**Architecture:** Протоколы по use-case потребителя: `<Сущность><Действие>`. Разделение `services/protocols.py` на `repositories/protocols.py` + `services/protocols.py`. TypedDict для FSM-структур.

**Tech Stack:** Python 3.13+, Protocol, TypedDict, Dishka DI

---

### Task 1: Split protocols.py — repository protocols

**Files:**
- Create: `call_bot/repositories/protocols.py`
- Modify: `call_bot/services/protocols.py` — remove repo protocols
- Modify: all files importing repo protocols — update import paths

**Step 1: Create `repositories/protocols.py` with ISP-split**

Move from `services/protocols.py` and split by use-case:

```python
# call_bot/repositories/protocols.py
"""Repository protocols — ISP-split by consumer use-case."""

from typing import Any, Protocol, runtime_checkable

from call_bot.models.contact import Contact
from call_bot.models.enums import ManagerRole
from call_bot.models.manager import Manager


@runtime_checkable
class ContactBatchReader(Protocol):
    """BatchService — circular batch fetching."""
    async def get_batch_after(self, after_id: int, count: int) -> list[Contact]: ...
    async def count_all(self) -> int: ...
    async def get_id_at_offset(self, offset: int) -> int: ...


@runtime_checkable
class ContactPhoneChecker(Protocol):
    """ImportService — check existing phones before import."""
    async def get_existing_phones(self, phones: list[str]) -> set[str]: ...


@runtime_checkable
class ContactByIdReader(Protocol):
    """Dialog getters — fetch single contact by ID."""
    async def get_by_id(self, contact_id: int) -> Contact: ...


@runtime_checkable
class ContactBulkWriter(Protocol):
    """ImportService — bulk insert new contacts."""
    async def bulk_insert(self, rows: list[dict[str, Any]]) -> int: ...


@runtime_checkable
class ManagerAuthChecker(Protocol):
    """Access middleware — check if user is registered manager."""
    async def get_by_telegram_id(self, telegram_id: int) -> Manager | None: ...


@runtime_checkable
class ManagerRoleReader(Protocol):
    """BatchService — get active managers for position calc."""
    async def get_active_by_role(self, role: ManagerRole) -> list[Manager]: ...


@runtime_checkable
class ManagerListReader(Protocol):
    """Manager management — list + detail views."""
    async def get_all(self) -> list[Manager]: ...
    async def get_by_id(self, manager_id: int) -> Manager | None: ...


@runtime_checkable
class ManagerActiveWriter(Protocol):
    """Manager management — activate/deactivate."""
    async def update_active(self, manager_id: int, *, is_active: bool) -> Manager: ...
```

**Step 2: Update imports in all consumers**

| File | Old import | New import |
|------|-----------|------------|
| `services/batch_service.py` | `ContactReader` | `ContactBatchReader` |
| `services/import_service.py` | `ContactReader, ContactWriter` | `ContactPhoneChecker, ContactBulkWriter` |
| `features/trainee/dialog/windows/contact_card.py` | `ContactReader` | `ContactByIdReader` |
| `features/trainee/middleware/access.py` | `ManagerReader` | `ManagerAuthChecker` |
| `features/topic/middleware/topic_access.py` | `ManagerReader` | `ManagerAuthChecker` |
| `features/trainee/dialog/windows/batch_list.py` | `ManagerReader` | `ManagerRoleReader` |
| `features/topic/handlers/managers.py` | `ManagerReader, ManagerWriter` | `ManagerListReader, ManagerActiveWriter` |
| `providers/contact.py` | `ContactReader, ContactWriter` | all Contact* protocols |
| `providers/manager.py` | `ManagerReader, ManagerWriter` | all Manager* protocols |

**Step 3: Update providers AnyOf**

```python
# providers/contact.py
from call_bot.repositories.protocols import (
    ContactBatchReader, ContactPhoneChecker,
    ContactByIdReader, ContactBulkWriter,
)

@provide
def contact_repo(self, client: AsyncClient) -> AnyOf[
    ContactRepository, ContactBatchReader, ContactPhoneChecker,
    ContactByIdReader, ContactBulkWriter,
]: ...

# providers/manager.py
from call_bot.repositories.protocols import (
    ManagerAuthChecker, ManagerRoleReader,
    ManagerListReader, ManagerActiveWriter,
)

@provide
def manager_repo(self, client: AsyncClient) -> AnyOf[
    ManagerRepository, ManagerAuthChecker, ManagerRoleReader,
    ManagerListReader, ManagerActiveWriter,
]: ...
```

**Step 4: Remove old protocols from `services/protocols.py`**

Delete `ContactReader`, `ContactWriter`, `ManagerReader`, `ManagerWriter`. Keep `CallInitiator`.

**Step 5: Run tests, fix import errors**

Run: `pytest tests/ -x -q`
Expected: fix any broken imports in tests, then all pass

**Step 6: Commit**

```bash
git add call_bot/repositories/protocols.py call_bot/services/protocols.py call_bot/providers/ call_bot/services/ call_bot/features/ tests/
git commit -m "add ISP repository protocols, split by consumer use-case"
```

---

### Task 2: Service protocols

**Files:**
- Modify: `call_bot/services/protocols.py` — add service protocols
- Modify: consumers — update imports

**Step 1: Add service protocols to `services/protocols.py`**

```python
# call_bot/services/protocols.py
"""Service protocols — ISP-split by consumer use-case."""

from typing import Protocol, runtime_checkable

from call_bot.services.webhook_result_store import CallResult


@runtime_checkable
class CallInitiator(Protocol):
    """Contact card — initiate phone call via Unitalk."""
    async def direct_call(self, *, sip: str, number: str, meta: str) -> None: ...


@runtime_checkable
class BatchProvider(Protocol):
    """Batch list getter — fetch contact batch for manager."""
    async def get_batch(self, last_contact_id: int) -> list: ...
    async def calc_start_position(self, *, manager_index: int, manager_count: int) -> int: ...


@runtime_checkable
class CsvImporter(Protocol):
    """Topic upload handler — import CSV file."""
    async def import_csv(self, content: bytes) -> "ImportResult": ...


@runtime_checkable
class WebhookResultWriter(Protocol):
    """Webhook handler — store call result."""
    async def store_result(self, telegram_id: int, contact_id: int, call_state: str, seconds_talk: int) -> None: ...


@runtime_checkable
class WebhookResultConsumer(Protocol):
    """Dialog getters — consume pending webhook results."""
    async def consume_results(self, telegram_id: int) -> dict[int, CallResult]: ...
```

**Step 2: Update imports in consumers**

| File | Old import | New import |
|------|-----------|------------|
| `features/trainee/dialog/windows/batch_list.py` | `BatchService` | `BatchProvider` |
| `features/trainee/dialog/windows/contact_card.py` | `WebhookResultStore` | `WebhookResultConsumer` |
| `features/trainee/dialog/windows/batch_list.py` | `WebhookResultStore` | `WebhookResultConsumer` |
| `features/topic/handlers/upload.py` | `ImportService` | `CsvImporter` |
| `webhook/unitalk.py` | `WebhookResultStore` | `WebhookResultWriter` |
| `CallInitiator` | already a protocol | no change |

**Step 3: Update providers AnyOf**

```python
# providers/batch.py
from call_bot.services.protocols import BatchProvider
# AnyOf[BatchService, BatchProvider]

# providers/import_.py
from call_bot.services.protocols import CsvImporter
# AnyOf[ImportService, CsvImporter]

# providers/webhook.py
from call_bot.services.protocols import WebhookResultWriter, WebhookResultConsumer
# AnyOf[WebhookResultStore, WebhookResultWriter, WebhookResultConsumer]
```

**Step 4: Run tests, fix imports**

Run: `pytest tests/ -x -q`
Expected: all pass

**Step 5: Commit**

```bash
git add call_bot/services/protocols.py call_bot/providers/ call_bot/features/ call_bot/webhook/ tests/
git commit -m "add ISP service protocols: BatchProvider, CsvImporter, WebhookResult*"
```

---

### Task 3: MessageTracker protocols + FSMMessageTracker

**Files:**
- Modify: `call_bot/features/topic/services/message_tracker.py`
- Create: `tests/features/topic/services/test_message_tracker.py`

**Step 1: Write failing tests for named methods**

```python
# tests/features/topic/services/test_message_tracker.py
import pytest
from unittest.mock import AsyncMock
from aiogram.fsm.context import FSMContext

from call_bot.features.topic.services.message_tracker import (
    FSMMessageTracker,
    MessageTracker,
    NamedMessageTracker,
)


@pytest.fixture
def state() -> FSMContext:
    state = AsyncMock(spec=FSMContext)
    state.get_data.return_value = {}
    return state


class TestProtocolCompliance:
    def test_fsm_implements_message_tracker(self, state: FSMContext) -> None:
        assert isinstance(FSMMessageTracker(state), MessageTracker)

    def test_fsm_implements_named_tracker(self, state: FSMContext) -> None:
        assert isinstance(FSMMessageTracker(state), NamedMessageTracker)


class TestTrackNamed:
    @pytest.mark.asyncio
    async def test_stores_and_adds_to_bulk(self, state: FSMContext) -> None:
        tracker = FSMMessageTracker(state)
        await tracker.track_named("list", 100)
        calls = state.update_data.call_args_list
        assert len(calls) >= 1


class TestGetNamed:
    @pytest.mark.asyncio
    async def test_returns_stored_id(self, state: FSMContext) -> None:
        state.get_data.return_value = {"named_msg:list": 100}
        assert await FSMMessageTracker(state).get_named("list") == 100

    @pytest.mark.asyncio
    async def test_returns_none_when_missing(self, state: FSMContext) -> None:
        assert await FSMMessageTracker(state).get_named("card") is None


class TestDeleteNamed:
    @pytest.mark.asyncio
    async def test_deletes_and_clears_key(self, state: FSMContext) -> None:
        state.get_data.return_value = {"named_msg:card": 555}
        bot = AsyncMock()
        await FSMMessageTracker(state).delete_named("card", bot, chat_id=123)
        bot.delete_message.assert_called_once_with(123, 555)

    @pytest.mark.asyncio
    async def test_noop_when_missing(self, state: FSMContext) -> None:
        bot = AsyncMock()
        await FSMMessageTracker(state).delete_named("card", bot, chat_id=123)
        bot.delete_message.assert_not_called()
```

**Step 2: Run tests — expect FAIL**

**Step 3: Implement (see Task 1 code from original plan)**

Rename `MessageTracker` class → `FSMMessageTracker`. Add `MessageTracker` and `NamedMessageTracker` protocols. Add `track_named`, `get_named`, `delete_named` methods.

**Step 4: Run tests — expect PASS**

**Step 5: Commit**

---

### Task 4: Update topic handlers — FSMMessageTracker imports

**Files:**
- Modify: `call_bot/features/topic/handlers/upload.py`
- Modify: `call_bot/features/topic/handlers/clear.py`
- Modify: `call_bot/features/topic/handlers/add_manager.py`

**Step 1: Replace imports**

```python
# Before
from call_bot.features.topic.services.message_tracker import MessageTracker
tracker = MessageTracker(state)

# After
from call_bot.features.topic.services.message_tracker import FSMMessageTracker
tracker = FSMMessageTracker(state)
```

**Step 2: Run tests — all pass**

**Step 3: Commit**

---

### Task 5: Refactor managers.py → NamedMessageTracker

**Files:**
- Modify: `call_bot/features/topic/handlers/managers.py`
- Modify: `tests/features/topic/handlers/test_managers.py`

**Step 1: Replace manual FSM keys with NamedMessageTracker**

- Remove `_MGR_LIST_MSG`, `_MGR_CARD_MSG` constants
- Remove `_delete_card_msg()`, `_refresh_list()` helpers
- Use `tracker.send_and_track()` + `tracker.track_named("mgr_list", msg_id)` for send
- Use `tracker.get_named("mgr_list")` for edit
- Use `tracker.delete_named("mgr_card", bot, chat_id)` for card deletion

```python
tracker: NamedMessageTracker = FSMMessageTracker(state)
```

**Step 2: Update tests, run — all pass**

**Step 3: Commit**

---

### Task 6: BatchEntry TypedDict

**Files:**
- Create: `call_bot/features/trainee/types.py`
- Modify: `call_bot/features/trainee/dialog/windows/batch_list.py`
- Modify: `call_bot/features/trainee/dialog/windows/contact_card.py`

**Step 1: Create TypedDict**

```python
# call_bot/features/trainee/types.py
"""Typed structures for trainee feature FSM data."""

from typing import NotRequired, TypedDict


class BatchEntry(TypedDict):
    contact_id: int
    call_state: str | None
    seconds_talk: NotRequired[int]
```

**Step 2: Replace `dict[str, Any]` with `BatchEntry` in both files**

All `batch: list[dict[str, Any]]` → `batch: list[BatchEntry]`
All `entry["contact_id"]`, `entry["call_state"]` get type checking.

**Step 3: Run mypy + tests — all pass**

**Step 4: Commit**

---

### Task 7: Update rules + architecture docs

**Files:**
- Modify: `.claude/rules/architecture.md`
- Modify: `.claude/rules/handlers.md`
- Modify: `.claude/rules/patterns.md`

**Step 1: Update architecture.md**

- Add `repositories/protocols.py` with all protocol names
- Update `services/protocols.py` description
- Update `message_tracker.py` description
- Add `features/trainee/types.py`

**Step 2: Update handlers.md**

- Rule: handlers depend on protocols, never concrete classes
- Rule: protocol naming `<Entity><Action>` — `ContactBatchReader`, `ManagerAuthChecker`
- Rule: `MessageTracker` for bulk, `NamedMessageTracker` for named messages

**Step 3: Commit**
