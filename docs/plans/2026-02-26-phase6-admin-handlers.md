# Phase 6: Admin Handlers — Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Implement the admin upload flow — `/upload` command triggers CSV file upload, AdminFilter restricts access, router-level error handler catches ImportValidationError.

**Architecture:** Two-step FSM flow: admin sends `/upload` → bot asks for CSV → admin sends document → handler downloads bytes → calls ImportService → replies with result. AdminFilter applied at router level blocks non-admins. Router error handler catches `ImportValidationError` and sends user-friendly message.

**Tech Stack:** aiogram 3 (Router, FSM, BaseFilter), Dishka (FromDishka auto_inject), ImportService (already exists), MockTelegramBot (integration tests)

---

### Task 1: AdminFilter

**Files:**
- Create: `call_bot/filters/__init__.py`
- Create: `call_bot/filters/roles.py`
- Test: `tests/filters/__init__.py`
- Test: `tests/filters/test_roles.py`

**Step 1: Write the failing test**

```python
# tests/filters/__init__.py
(empty)

# tests/filters/test_roles.py
"""Tests for role-based access filters."""

from unittest.mock import MagicMock

import pytest
from aiogram.types import Message, User

from call_bot.filters.roles import AdminFilter


def _make_message(user_id: int) -> Message:
    """Create a minimal Message mock with given user_id."""
    msg = MagicMock(spec=Message)
    msg.from_user = MagicMock(spec=User)
    msg.from_user.id = user_id
    return msg


def _make_message_no_user() -> Message:
    """Create a Message mock with no from_user."""
    msg = MagicMock(spec=Message)
    msg.from_user = None
    return msg


class TestAdminFilter:
    @pytest.mark.asyncio
    async def test_allows_admin(self) -> None:
        # 123456789 is in ADMIN_IDS from .env.test
        f = AdminFilter()
        msg = _make_message(123456789)
        assert await f(msg) is True

    @pytest.mark.asyncio
    async def test_rejects_non_admin(self) -> None:
        f = AdminFilter()
        msg = _make_message(999999999)
        assert await f(msg) is False

    @pytest.mark.asyncio
    async def test_rejects_no_user(self) -> None:
        f = AdminFilter()
        msg = _make_message_no_user()
        assert await f(msg) is False
```

**Step 2: Run test to verify it fails**

Run: `python -m pytest tests/filters/test_roles.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'call_bot.filters.roles'`

**Step 3: Write minimal implementation**

```python
# call_bot/filters/__init__.py
(empty)

# call_bot/filters/roles.py
"""Role-based access filters."""

from aiogram.filters import Filter
from aiogram.types import Message

from call_bot.config import get_settings


class AdminFilter(Filter):
    """Allow only users whose ID is in Settings.admin_ids."""

    async def __call__(self, message: Message) -> bool:
        if message.from_user is None:
            return False
        settings = get_settings()
        return message.from_user.id in settings.admin_ids
```

**Step 4: Run test to verify it passes**

Run: `python -m pytest tests/filters/test_roles.py -v`
Expected: PASS (3 tests)

**Step 5: Commit**

```
git add call_bot/filters/ tests/filters/
git commit -m "feat(phase6): add AdminFilter for role-based access"
```

---

### Task 2: AdminSG FSM State

**Files:**
- Create: `call_bot/states/admin.py`
- Test: `tests/states/test_admin.py`

**Step 1: Write the failing test**

```python
# tests/states/test_admin.py
"""Tests for admin FSM states."""

from aiogram.fsm.state import StatesGroup

from call_bot.states.admin import AdminSG


class TestAdminSG:
    def test_is_states_group(self) -> None:
        assert issubclass(AdminSG, StatesGroup)

    def test_has_waiting_csv_state(self) -> None:
        assert hasattr(AdminSG, "waiting_csv")

    def test_exactly_one_state(self) -> None:
        states = AdminSG.__all_states__
        assert len(states) == 1
```

**Step 2: Run test to verify it fails**

Run: `python -m pytest tests/states/test_admin.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'call_bot.states.admin'`

**Step 3: Write minimal implementation**

```python
# call_bot/states/admin.py
"""Admin FSM states for non-dialog flows."""

from aiogram.fsm.state import State, StatesGroup


class AdminSG(StatesGroup):
    """Admin upload flow: /upload → waiting for CSV document."""

    waiting_csv = State()
```

**Step 4: Run test to verify it passes**

Run: `python -m pytest tests/states/test_admin.py -v`
Expected: PASS (3 tests)

**Step 5: Commit**

```
git add call_bot/states/admin.py tests/states/test_admin.py
git commit -m "feat(phase6): add AdminSG FSM state for upload flow"
```

---

### Task 3: AdminTemplates

**Files:**
- Modify: `call_bot/templates/messages.py`
- Test: `tests/templates/test_admin_templates.py`

**Step 1: Write the failing test**

```python
# tests/templates/test_admin_templates.py
"""Tests for admin message templates."""

from call_bot.templates.messages import AdminTemplates


class TestAdminTemplates:
    def test_request_csv_file(self) -> None:
        text = AdminTemplates.request_csv_file()
        assert isinstance(text, str)
        assert "CSV" in text

    def test_import_result_all_imported(self) -> None:
        text = AdminTemplates.import_result(
            total=50, imported=50, skipped=0, errors=[],
        )
        assert "50" in text
        assert isinstance(text, str)

    def test_import_result_with_skipped(self) -> None:
        text = AdminTemplates.import_result(
            total=50, imported=45, skipped=5, errors=[],
        )
        assert "45" in text
        assert "5" in text

    def test_import_result_with_errors(self) -> None:
        text = AdminTemplates.import_result(
            total=50,
            imported=40,
            skipped=5,
            errors=["Row 3: empty phone", "Row 7: empty phone"],
        )
        assert "40" in text
        assert "2" in text  # error count

    def test_import_error(self) -> None:
        text = AdminTemplates.import_error("CSV must contain a 'phone' column")
        assert "phone" in text
        assert isinstance(text, str)

    def test_frozen_dataclass(self) -> None:
        t = AdminTemplates()
        assert hasattr(t, "__dataclass_fields__")
```

**Step 2: Run test to verify it fails**

Run: `python -m pytest tests/templates/test_admin_templates.py -v`
Expected: FAIL — `ImportError: cannot import name 'AdminTemplates'`

**Step 3: Write minimal implementation**

Add to `call_bot/templates/messages.py` after the `ManagerTemplates` class:

```python
@dataclass(frozen=True, slots=True)
class AdminTemplates:
    """Admin-facing message templates. All methods are @staticmethod."""

    @staticmethod
    def request_csv_file() -> str:
        return "\U0001f4c1 Отправьте CSV файл с контактами.\nОбязательная колонка: phone"

    @staticmethod
    def import_result(
        *,
        total: int,
        imported: int,
        skipped: int,
        errors: list[str],
    ) -> str:
        lines = [f"\u2705 Импорт завершён: {imported} из {total}"]
        if skipped:
            lines.append(f"\u23ed Пропущено дубликатов: {skipped}")
        if errors:
            lines.append(f"\u26a0\ufe0f Ошибок: {len(errors)}")
        return "\n".join(lines)

    @staticmethod
    def import_error(message: str) -> str:
        return f"\u274c Ошибка импорта: {message}"
```

**Step 4: Run test to verify it passes**

Run: `python -m pytest tests/templates/test_admin_templates.py -v`
Expected: PASS (6 tests)

**Step 5: Commit**

```
git add call_bot/templates/messages.py tests/templates/test_admin_templates.py
git commit -m "feat(phase6): add AdminTemplates for upload flow messages"
```

---

### Task 4: Admin Router + Upload Handlers

**Files:**
- Create: `call_bot/handlers/admin/__init__.py`
- Create: `call_bot/handlers/admin/upload.py`
- Create: `tests/handlers/test_admin_upload.py`

**Context: how MockTelegramBot works**

`MockTelegramBot(dp, user_id=N)` creates a test client. The mock server handles `getFile` and file download (`/file/bot{token}/...`), returning fake bytes. Since `ImportService` is mocked, the actual bytes don't matter — we verify the handler calls the service and returns the right response.

Default `user_id=123456789` matches `ADMIN_IDS` in `.env.test`, so the default mock user is an admin.

**Step 1: Write the failing integration tests**

```python
# tests/handlers/test_admin_upload.py
"""Tests for admin /upload handler — CSV import flow."""

from collections.abc import AsyncIterator
from unittest.mock import AsyncMock

import pytest
import pytest_asyncio
from aiogram import Dispatcher
from aiogram.fsm.storage.memory import MemoryStorage
from dishka import Provider, Scope, make_async_container, provide
from dishka.integrations.aiogram import setup_dishka

from call_bot.errors import ImportValidationError
from call_bot.handlers.admin import admin_router
from call_bot.services.import_service import ImportService
from call_bot.services.results import ImportResult
from tests.mock_server import MockTelegramBot


class MockHolder:
    """Holds all mock dependencies for admin handler tests."""

    def __init__(self) -> None:
        self.import_service = AsyncMock(spec=ImportService)


class _MockProvider(Provider):
    """Test DI provider that returns mocks from MockHolder."""

    scope = Scope.REQUEST

    def __init__(self, holder: MockHolder) -> None:
        super().__init__()
        self._holder = holder

    @provide
    def import_service(self) -> ImportService:
        return self._holder.import_service


@pytest.fixture
def holder() -> MockHolder:
    return MockHolder()


@pytest_asyncio.fixture
async def dp(holder: MockHolder) -> AsyncIterator[Dispatcher]:
    """Create dispatcher with admin router and test DI."""
    dp = Dispatcher(storage=MemoryStorage())
    dp.include_router(admin_router)
    container = make_async_container(_MockProvider(holder))
    setup_dishka(container=container, router=dp, auto_inject=True)
    yield dp
    admin_router._parent_router = None
    await container.close()


class TestUploadCommand:
    @pytest.mark.asyncio
    async def test_upload_asks_for_csv(
        self,
        dp: Dispatcher,
    ) -> None:
        """Admin sends /upload -> bot asks for CSV file."""
        async with MockTelegramBot(dp) as bot:
            await bot.send_message("/upload")

            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            assert "CSV" in last.text

    @pytest.mark.asyncio
    async def test_non_admin_ignored(
        self,
        dp: Dispatcher,
    ) -> None:
        """Non-admin sends /upload -> no response."""
        async with MockTelegramBot(dp, user_id=999999999) as bot:
            await bot.send_message("/upload")

            last = bot.get_last_bot_message()
            assert last is None


class TestCsvUpload:
    @pytest.mark.asyncio
    async def test_csv_upload_success(
        self,
        dp: Dispatcher,
        holder: MockHolder,
    ) -> None:
        """Admin uploads CSV -> bot shows import result."""
        holder.import_service.import_csv.return_value = ImportResult(
            total=50, imported=45, skipped=5, errors=[],
        )

        async with MockTelegramBot(dp) as bot:
            await bot.send_message("/upload")
            await bot.send_document(
                file_name="contacts.csv",
                mime_type="text/csv",
            )

            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            assert "45" in last.text
            assert "50" in last.text

    @pytest.mark.asyncio
    async def test_csv_upload_calls_service(
        self,
        dp: Dispatcher,
        holder: MockHolder,
    ) -> None:
        """Handler downloads file and passes bytes to ImportService."""
        holder.import_service.import_csv.return_value = ImportResult(
            total=10, imported=10, skipped=0, errors=[],
        )

        async with MockTelegramBot(dp) as bot:
            await bot.send_message("/upload")
            await bot.send_document(
                file_name="contacts.csv",
                mime_type="text/csv",
            )

            holder.import_service.import_csv.assert_called_once()
            args = holder.import_service.import_csv.call_args
            assert isinstance(args[0][0], bytes)

    @pytest.mark.asyncio
    async def test_csv_upload_validation_error(
        self,
        dp: Dispatcher,
        holder: MockHolder,
    ) -> None:
        """ImportValidationError -> bot shows error message."""
        holder.import_service.import_csv.side_effect = ImportValidationError(
            "CSV must contain a 'phone' column",
        )

        async with MockTelegramBot(dp) as bot:
            await bot.send_message("/upload")
            await bot.send_document(
                file_name="contacts.csv",
                mime_type="text/csv",
            )

            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            assert "phone" in last.text

    @pytest.mark.asyncio
    async def test_non_document_in_waiting_state(
        self,
        dp: Dispatcher,
    ) -> None:
        """Admin sends text while waiting for CSV -> reminder."""
        async with MockTelegramBot(dp) as bot:
            await bot.send_message("/upload")
            await bot.send_message("hello")

            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            assert "CSV" in last.text
```

**Step 2: Run tests to verify they fail**

Run: `python -m pytest tests/handlers/test_admin_upload.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'call_bot.handlers.admin'`

**Step 3: Write the admin router with error handler**

```python
# call_bot/handlers/admin/__init__.py
"""Admin router with router-level error handler."""

from aiogram import Router
from aiogram.types import ErrorEvent

import structlog

from call_bot.errors import ImportValidationError
from call_bot.filters.roles import AdminFilter
from call_bot.templates.messages import AdminTemplates

logger = structlog.get_logger(__name__)

admin_router = Router(name="admin")
admin_router.message.filter(AdminFilter())


@admin_router.errors()
async def admin_error_handler(event: ErrorEvent) -> bool:
    """Handle admin-specific errors with user-friendly messages."""
    if isinstance(event.exception, ImportValidationError):
        logger.warning(
            "import_validation_error",
            error=event.exception.message,
        )
        if event.update.message is not None:
            await event.update.message.answer(
                AdminTemplates.import_error(event.exception.message),
            )
        return True
    return False


# Import handlers to register them on admin_router
import call_bot.handlers.admin.upload  # noqa: F401, E402
```

**Step 4: Write the upload handlers**

```python
# call_bot/handlers/admin/upload.py
"""Admin /upload handler -- CSV import flow."""

import io

from aiogram import F
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import Message
from dishka.integrations.aiogram import FromDishka

from call_bot.handlers.admin import admin_router
from call_bot.services.import_service import ImportService
from call_bot.states.admin import AdminSG
from call_bot.templates.messages import AdminTemplates


@admin_router.message(Command("upload"))
async def cmd_upload(message: Message, state: FSMContext) -> None:
    """Ask admin to send a CSV file."""
    await state.set_state(AdminSG.waiting_csv)
    await message.answer(AdminTemplates.request_csv_file())


@admin_router.message(AdminSG.waiting_csv, F.document)
async def handle_csv_upload(
    message: Message,
    state: FSMContext,
    import_service: FromDishka[ImportService],
) -> None:
    """Download CSV document and import contacts."""
    buf = await message.bot.download(message.document)
    content = buf.read()
    result = await import_service.import_csv(content)
    await state.clear()
    await message.answer(
        AdminTemplates.import_result(
            total=result.total,
            imported=result.imported,
            skipped=result.skipped,
            errors=result.errors,
        ),
    )


@admin_router.message(AdminSG.waiting_csv)
async def handle_non_document_in_upload(message: Message) -> None:
    """Remind admin to send a CSV file."""
    await message.answer(AdminTemplates.request_csv_file())
```

**Step 5: Run tests to verify they pass**

Run: `python -m pytest tests/handlers/test_admin_upload.py -v`
Expected: PASS (6 tests)

**Step 6: Run full test suite**

Run: `python -m pytest -v`
Expected: All tests pass (253 existing + ~18 new)

**Step 7: Commit**

```
git add call_bot/handlers/admin/ tests/handlers/test_admin_upload.py
git commit -m "feat(phase6): add admin /upload handler with CSV import flow"
```

---

### Post-implementation checklist

After all tasks pass, run the mandatory post-work sequence:

1. `/lint` — ruff + mypy + PyCharm diagnostics, fix all issues
2. `/test` — run all tests, fix failures
3. `/test-quality` — hypothesis + mutmut
4. `/audit` — complexity, dead code, security, typing, error handling
5. `/commit` — commit the result
6. `/progress` — update PROGRESS.md

### Files created (summary)

| File | Purpose |
|------|---------|
| `call_bot/filters/__init__.py` | Empty package init |
| `call_bot/filters/roles.py` | `AdminFilter(BaseFilter)` — checks `user_id in settings.admin_ids` |
| `call_bot/states/admin.py` | `AdminSG(StatesGroup)` — `waiting_csv` state |
| `call_bot/handlers/admin/__init__.py` | `admin_router` + `admin_error_handler` for `ImportValidationError` |
| `call_bot/handlers/admin/upload.py` | `cmd_upload` + `handle_csv_upload` + `handle_non_document_in_upload` |
| `tests/filters/__init__.py` | Empty package init |
| `tests/filters/test_roles.py` | 3 unit tests for AdminFilter |
| `tests/states/test_admin.py` | 3 unit tests for AdminSG |
| `tests/templates/test_admin_templates.py` | 6 unit tests for AdminTemplates |
| `tests/handlers/test_admin_upload.py` | 6 integration tests for upload flow |

### Files modified (summary)

| File | What changes |
|------|-------------|
| `call_bot/templates/messages.py` | Add `AdminTemplates` frozen dataclass |
