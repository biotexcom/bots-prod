# Phase 10 — Config + Cleanup Old Code

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Remove hardcoded admin/manager ID lists from Settings, replace with DB-driven role checking, add owner_group_id/owner_thread_id/bot_lang to config.

**Architecture:** AdminFilter (hardcoded IDs) → OwnerFilter (DB query via ManagerReader). AdminSG moves inside `features/admin_upload/` as local state. Settings loses `admin_ids`/`manager_ids`, gains `owner_group_id`/`owner_thread_id`/`bot_lang`.

**Tech Stack:** pydantic-settings, aiogram filters, dishka DI, pytest-asyncio

---

### Task 1: Update Settings — remove old fields, add new

**Files:**
- Modify: `call_bot/config.py:24-29`
- Modify: `.env`
- Modify: `.env.test`

**Step 1: Update `call_bot/config.py`**

Remove `admin_ids` and `manager_ids`, add new fields:

```python
class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        frozen=True,
        env_file=_ENV_FILE,
        case_sensitive=False,
        extra="ignore",
    )

    bot_token: str
    supabase_url: str
    supabase_key: str
    owner_group_id: int
    owner_thread_id: int
    bot_lang: str = "ru"
    debug: bool = False
```

**Step 2: Update `.env`**

Remove `ADMIN_IDS`, `MANAGER_IDS`. Add:
```
OWNER_GROUP_ID=-1001234567890
OWNER_THREAD_ID=5
BOT_LANG=ru
```

**Step 3: Update `.env.test`**

Remove `ADMIN_IDS`, `MANAGER_IDS`. Add:
```
OWNER_GROUP_ID=-1001234567890
OWNER_THREAD_ID=42
BOT_LANG=ru
```

**Step 4: Update `tests/test_config.py`**

Rewrite all tests to use new fields instead of `admin_ids`/`manager_ids`:

```python
import pytest
from pydantic import ValidationError

from call_bot.config import Settings, get_settings


def _env_vars(monkeypatch: pytest.MonkeyPatch, **overrides: str) -> None:
    """Set minimal valid env vars, with optional overrides."""
    defaults = {
        "BOT_TOKEN": "test-token-123",
        "SUPABASE_URL": "https://test.supabase.co",
        "SUPABASE_KEY": "test-key-abc",
        "OWNER_GROUP_ID": "-1001234567890",
        "OWNER_THREAD_ID": "42",
    }
    defaults.update(overrides)
    for key, val in defaults.items():
        monkeypatch.setenv(key, val)


class TestSettings:
    def test_loads_from_env_vars(self, monkeypatch: pytest.MonkeyPatch) -> None:
        _env_vars(monkeypatch)

        settings = Settings(_env_file=None)  # type: ignore[call-arg]

        assert settings.bot_token == "test-token-123"
        assert settings.supabase_url == "https://test.supabase.co"
        assert settings.supabase_key == "test-key-abc"
        assert settings.owner_group_id == -1001234567890
        assert settings.owner_thread_id == 42

    def test_frozen(self, monkeypatch: pytest.MonkeyPatch) -> None:
        _env_vars(monkeypatch)
        settings = Settings(_env_file=None)  # type: ignore[call-arg]
        with pytest.raises(ValidationError):
            settings.bot_token = "new"

    def test_missing_required_field_raises(
        self,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        monkeypatch.delenv("BOT_TOKEN", raising=False)
        monkeypatch.delenv("SUPABASE_URL", raising=False)
        monkeypatch.delenv("SUPABASE_KEY", raising=False)
        monkeypatch.delenv("OWNER_GROUP_ID", raising=False)
        monkeypatch.delenv("OWNER_THREAD_ID", raising=False)

        with pytest.raises(ValidationError):
            Settings(_env_file=None)  # type: ignore[call-arg]

    def test_get_settings_returns_same_instance(self) -> None:
        get_settings.cache_clear()
        s1 = get_settings()
        s2 = get_settings()
        assert s1 is s2
        get_settings.cache_clear()

    def test_debug_defaults_to_false(self, monkeypatch: pytest.MonkeyPatch) -> None:
        _env_vars(monkeypatch)
        monkeypatch.delenv("DEBUG", raising=False)
        s = Settings(_env_file=None)  # type: ignore[call-arg]
        assert s.debug is False

    def test_debug_true_from_env(self, monkeypatch: pytest.MonkeyPatch) -> None:
        _env_vars(monkeypatch, DEBUG="true")
        s = Settings(_env_file=None)  # type: ignore[call-arg]
        assert s.debug is True

    def test_bot_lang_defaults_to_ru(self, monkeypatch: pytest.MonkeyPatch) -> None:
        _env_vars(monkeypatch)
        monkeypatch.delenv("BOT_LANG", raising=False)
        s = Settings(_env_file=None)  # type: ignore[call-arg]
        assert s.bot_lang == "ru"

    def test_bot_lang_from_env(self, monkeypatch: pytest.MonkeyPatch) -> None:
        _env_vars(monkeypatch, BOT_LANG="uz")
        s = Settings(_env_file=None)  # type: ignore[call-arg]
        assert s.bot_lang == "uz"

    def test_loads_from_env_file(self) -> None:
        get_settings.cache_clear()
        settings = get_settings()
        assert settings.supabase_url != ""
        assert settings.bot_token != ""
        get_settings.cache_clear()
```

**Step 5: Run tests**

Run: `pytest tests/test_config.py -v`
Expected: all PASS

**Step 6: Commit**

```bash
git add call_bot/config.py .env .env.test tests/test_config.py
git commit -m "refactor: replace admin_ids/manager_ids with owner_group_id, owner_thread_id, bot_lang"
```

---

### Task 2: Create OwnerFilter — DB-driven role check

**Files:**
- Create: `call_bot/filters/roles.py` (replace content entirely)
- Test: `tests/filters/test_roles.py` (replace content entirely)

**Step 1: Write the failing tests**

Replace `tests/filters/test_roles.py`:

```python
"""Tests for role-based access filters."""

from unittest.mock import AsyncMock

import pytest

from call_bot.filters.roles import OwnerFilter
from call_bot.models.enums import ManagerRole
from call_bot.models.manager import Manager
from call_bot.services.protocols import ManagerReader

OWNER_ID = 111
NON_OWNER_ID = 999
UNKNOWN_ID = 888


def _make_manager(telegram_id: int, role: ManagerRole, *, is_active: bool = True) -> Manager:
    return Manager(
        id=1,
        telegram_id=telegram_id,
        name="Test",
        real_name=None,
        role=role,
        is_active=is_active,
        created_at="2026-01-01T00:00:00Z",
    )


def _make_reader(manager: Manager | None) -> ManagerReader:
    reader = AsyncMock(spec=ManagerReader)
    reader.get_by_telegram_id.return_value = manager
    return reader


class TestOwnerFilter:
    @pytest.mark.asyncio
    async def test_allows_active_owner(self) -> None:
        manager = _make_manager(OWNER_ID, ManagerRole.OWNER)
        reader = _make_reader(manager)
        f = OwnerFilter(reader)
        assert await f(OWNER_ID) is True

    @pytest.mark.asyncio
    async def test_rejects_manager_role(self) -> None:
        manager = _make_manager(NON_OWNER_ID, ManagerRole.MANAGER)
        reader = _make_reader(manager)
        f = OwnerFilter(reader)
        assert await f(NON_OWNER_ID) is False

    @pytest.mark.asyncio
    async def test_rejects_inactive_owner(self) -> None:
        manager = _make_manager(OWNER_ID, ManagerRole.OWNER, is_active=False)
        reader = _make_reader(manager)
        f = OwnerFilter(reader)
        assert await f(OWNER_ID) is False

    @pytest.mark.asyncio
    async def test_rejects_unknown_user(self) -> None:
        reader = _make_reader(None)
        f = OwnerFilter(reader)
        assert await f(UNKNOWN_ID) is False
```

**Step 2: Run tests to verify they fail**

Run: `pytest tests/filters/test_roles.py -v`
Expected: FAIL (OwnerFilter does not exist yet)

**Step 3: Write implementation**

Replace `call_bot/filters/roles.py`:

```python
"""Role-based access filters — DB-driven via ManagerReader."""

from call_bot.models.enums import ManagerRole
from call_bot.services.protocols import ManagerReader


class OwnerFilter:
    """Check if user is an active owner in the managers table."""

    __slots__ = ("_reader",)

    def __init__(self, reader: ManagerReader) -> None:
        self._reader = reader

    async def __call__(self, telegram_id: int) -> bool:
        manager = await self._reader.get_by_telegram_id(telegram_id)
        if manager is None:
            return False
        return manager.role == ManagerRole.OWNER and manager.is_active
```

Note: This is a plain class, NOT an aiogram Filter. It takes `telegram_id: int` (a primitive), not `Message`. The `admin_upload` feature will call it explicitly in its setup. This keeps the filter testable without Telegram types and reusable in Phase 13 (TopicAccessMiddleware).

**Step 4: Run tests**

Run: `pytest tests/filters/test_roles.py -v`
Expected: all PASS

**Step 5: Commit**

```bash
git add call_bot/filters/roles.py tests/filters/test_roles.py
git commit -m "refactor: replace AdminFilter with DB-driven OwnerFilter"
```

---

### Task 3: Refactor admin_upload — use OwnerFilter + local state

**Files:**
- Modify: `call_bot/features/admin_upload/__init__.py` (full rewrite)
- Delete: `call_bot/states/admin.py`
- Modify: `tests/features/test_admin_upload.py` (full rewrite)
- Delete: `tests/states/test_admin.py`

**Step 1: Write the updated tests**

Replace `tests/features/test_admin_upload.py`:

```python
"""Tests for admin /upload handler -- CSV import flow."""

from collections.abc import AsyncIterator
from unittest.mock import AsyncMock

import pytest
import pytest_asyncio
from aiogram import Dispatcher
from aiogram.fsm.storage.memory import MemoryStorage
from dishka import Provider, Scope, make_async_container, provide
from dishka.integrations.aiogram import setup_dishka

from call_bot.errors import ImportValidationError
from call_bot.features.admin_upload import setup as setup_admin_upload
from call_bot.models.enums import ManagerRole
from call_bot.models.manager import Manager
from call_bot.services.import_service import ImportService
from call_bot.services.protocols import ManagerReader
from call_bot.services.results import ImportResult
from tests.mock_server import MockTelegramBot

OWNER_ID = 123456789
NON_OWNER_ID = 999999999


def _make_owner() -> Manager:
    return Manager(
        id=1,
        telegram_id=OWNER_ID,
        name="Admin",
        real_name=None,
        role=ManagerRole.OWNER,
        is_active=True,
        created_at="2026-01-01T00:00:00Z",
    )


class MockHolder:
    """Holds all mock dependencies for admin handler tests."""

    def __init__(self) -> None:
        self.import_service = AsyncMock(spec=ImportService)
        self.manager_reader = AsyncMock(spec=ManagerReader)
        # By default, OWNER_ID is an active owner
        self.manager_reader.get_by_telegram_id.side_effect = (
            lambda tid: _make_owner() if tid == OWNER_ID else None
        )


class _MockProvider(Provider):
    """Test DI provider that returns mocks from MockHolder."""

    scope = Scope.REQUEST

    def __init__(self, holder: MockHolder) -> None:
        super().__init__()
        self._holder = holder

    @provide
    def import_service(self) -> ImportService:
        return self._holder.import_service

    @provide
    def manager_reader(self) -> ManagerReader:
        return self._holder.manager_reader


@pytest.fixture
def holder() -> MockHolder:
    return MockHolder()


@pytest_asyncio.fixture
async def dp(holder: MockHolder) -> AsyncIterator[Dispatcher]:
    """Create dispatcher with admin router and test DI."""
    dp = Dispatcher(storage=MemoryStorage())
    dp.include_router(setup_admin_upload())
    container = make_async_container(_MockProvider(holder))
    setup_dishka(container=container, router=dp, auto_inject=True)
    yield dp
    await container.close()


class TestUploadCommand:
    @pytest.mark.asyncio
    async def test_upload_asks_for_csv(
        self,
        dp: Dispatcher,
    ) -> None:
        """Owner sends /upload -> bot asks for CSV file."""
        async with MockTelegramBot(dp, user_id=OWNER_ID) as bot:
            await bot.send_message("/upload")

            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            assert "CSV" in last.text

    @pytest.mark.asyncio
    async def test_non_owner_ignored(
        self,
        dp: Dispatcher,
    ) -> None:
        """Non-owner sends /upload -> no response."""
        async with MockTelegramBot(dp, user_id=NON_OWNER_ID) as bot:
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
        """Owner uploads CSV -> bot shows import result."""
        holder.import_service.import_csv.return_value = ImportResult(
            total=50,
            imported=45,
            skipped=5,
            errors=[],
        )

        async with MockTelegramBot(dp, user_id=OWNER_ID) as bot:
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
            total=10,
            imported=10,
            skipped=0,
            errors=[],
        )

        async with MockTelegramBot(dp, user_id=OWNER_ID) as bot:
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

        async with MockTelegramBot(dp, user_id=OWNER_ID) as bot:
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
        """Owner sends text while waiting for CSV -> reminder."""
        async with MockTelegramBot(dp, user_id=OWNER_ID) as bot:
            await bot.send_message("/upload")
            await bot.send_message("hello")

            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            assert "csv" in last.text.lower()

    @pytest.mark.asyncio
    async def test_non_csv_document_rejected(
        self,
        dp: Dispatcher,
    ) -> None:
        """Owner sends PDF while waiting for CSV -> rejection."""
        async with MockTelegramBot(dp, user_id=OWNER_ID) as bot:
            await bot.send_message("/upload")
            await bot.send_document(
                file_name="report.pdf",
                mime_type="application/pdf",
            )

            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            assert "csv" in last.text.lower()

    @pytest.mark.asyncio
    async def test_state_cleared_after_success(
        self,
        dp: Dispatcher,
        holder: MockHolder,
    ) -> None:
        """FSM state is cleared after successful import."""
        holder.import_service.import_csv.return_value = ImportResult(
            total=10,
            imported=10,
            skipped=0,
            errors=[],
        )

        async with MockTelegramBot(dp, user_id=OWNER_ID) as bot:
            await bot.send_message("/upload")
            await bot.send_document(
                file_name="contacts.csv",
                mime_type="text/csv",
            )

            await bot.send_message("hello after import")

            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            assert "10" in last.text

    @pytest.mark.asyncio
    async def test_document_without_filename_rejected(
        self,
        dp: Dispatcher,
    ) -> None:
        """Document with no file_name is treated as non-csv."""
        async with MockTelegramBot(dp, user_id=OWNER_ID) as bot:
            await bot.send_message("/upload")
            await bot.send_document(
                file_name=None,
                mime_type="application/octet-stream",
            )

            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            assert "csv" in last.text.lower()
```

**Step 2: Run tests to verify they fail**

Run: `pytest tests/features/test_admin_upload.py -v`
Expected: FAIL (OwnerFilter not wired, AdminSG still imported)

**Step 3: Rewrite `call_bot/features/admin_upload/__init__.py`**

Key changes:
- Local `_AdminUploadSG` state instead of imported `AdminSG`
- `OwnerFilter` via DI (`ManagerReader`) instead of `AdminFilter` from settings
- aiogram `Filter` wrapper that resolves `ManagerReader` from Dishka

```python
"""Admin /upload feature — CSV import flow (owner-only)."""

import structlog
from aiogram import F, Router
from aiogram.filters import BaseFilter, Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import ErrorEvent, Message
from dishka import AsyncContainer
from dishka.integrations.aiogram import CONTAINER_NAME, FromDishka, inject

from call_bot.errors import ImportValidationError
from call_bot.filters.roles import OwnerFilter
from call_bot.services.import_service import ImportService
from call_bot.services.protocols import ManagerReader
from call_bot.templates.messages import AdminTemplates

logger = structlog.get_logger(__name__)


class _AdminUploadSG(StatesGroup):
    """Local FSM state for /upload flow."""

    waiting_csv = State()


class _OwnerOnlyFilter(BaseFilter):
    """Aiogram filter that checks owner role via DB."""

    async def __call__(self, message: Message) -> bool:
        if message.from_user is None:
            return False
        container: AsyncContainer = message.bot.workflow_data[CONTAINER_NAME]  # type: ignore[union-attr]
        async with container() as request_container:
            reader = await request_container.get(ManagerReader)
            owner_filter = OwnerFilter(reader)
            return await owner_filter(message.from_user.id)


def setup() -> Router:
    """Create router with admin upload handlers."""
    router = Router(name="admin_upload")
    router.message.filter(_OwnerOnlyFilter())

    @router.message(Command("upload"))
    async def cmd_upload(message: Message, state: FSMContext) -> None:
        """Ask owner to send a CSV file."""
        await state.set_state(_AdminUploadSG.waiting_csv)
        await message.answer(AdminTemplates.request_csv_file())

    @router.message(_AdminUploadSG.waiting_csv, F.document)
    @inject
    async def handle_csv_upload(
        message: Message,
        state: FSMContext,
        import_service: FromDishka[ImportService],
    ) -> None:
        """Download CSV document and import contacts."""
        assert message.document is not None
        file_name = message.document.file_name or ""
        if not file_name.lower().endswith(".csv"):
            await message.answer(AdminTemplates.invalid_file())
            return

        assert message.bot is not None
        buf = await message.bot.download(message.document)
        assert buf is not None
        content = buf.read()

        result = await import_service.import_csv(content)
        await state.clear()

        logger.info(
            "csv_import_completed",
            total=result.total,
            imported=result.imported,
            skipped=result.skipped,
            error_count=len(result.errors),
        )

        await message.answer(
            AdminTemplates.import_result(
                total=result.total,
                imported=result.imported,
                skipped=result.skipped,
                errors=result.errors,
            ),
        )

    @router.message(_AdminUploadSG.waiting_csv)
    async def handle_non_document_in_upload(message: Message) -> None:
        """Remind owner to send a CSV file."""
        await message.answer(AdminTemplates.request_csv_file())

    @router.errors()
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

    return router
```

**Step 4: Delete old files**

```bash
rm call_bot/states/admin.py
rm tests/states/test_admin.py
```

**Step 5: Run tests**

Run: `pytest tests/features/test_admin_upload.py tests/filters/test_roles.py -v`
Expected: all PASS

**Step 6: Commit**

```bash
git add -A
git commit -m "refactor: admin_upload uses DB-driven OwnerFilter, delete AdminSG"
```

---

### Task 4: Cleanup — delete empty state module, verify no stale references

**Files:**
- Modify: `call_bot/states/__init__.py` (should stay, still has ManagerSG)
- Verify: no remaining references to `admin_ids`, `manager_ids`, `AdminFilter`, `AdminSG`

**Step 1: Verify no stale references**

Run: `grep -r "admin_ids\|manager_ids\|AdminFilter\|AdminSG\|states.admin" call_bot/ tests/ --include="*.py"`
Expected: no matches

**Step 2: Run full test suite**

Run: `pytest -v`
Expected: all PASS

**Step 3: Commit (if any leftover cleanup)**

```bash
git commit -m "chore: remove stale references to admin_ids/manager_ids"
```

---

### Task 5: Update rules — architecture.md, handlers.md

**Files:**
- Modify: `.claude/rules/architecture.md` — remove `filters/roles.py` from structure, note OwnerFilter
- Modify: `.claude/rules/handlers.md` — update AdminFilter references to OwnerFilter pattern

Per development-plan.md rule update schedule (Phase 10):
> `handlers.md` — убрать admin patterns, AdminFilter

**Step 1: Update `.claude/rules/handlers.md`**

- Item 10: Change `AdminFilter(Filter)` → `OwnerFilter(ManagerReader)` in `filters/roles.py`; DB-driven, not hardcoded
- Item 12: Update `AdminSG.waiting_csv` → `_AdminUploadSG.waiting_csv` (local to feature)
- Item 14: Keep as-is (still applies)
- Item 15: Keep as-is (still applies)

**Step 2: Update `.claude/rules/architecture.md`**

- Update project structure: `filters/roles.py` now has `OwnerFilter(ManagerReader)` instead of `AdminFilter`
- Remove `states/admin.py` from structure
- Note `_AdminUploadSG` is local to `features/admin_upload/`

**Step 3: Commit**

```bash
git add .claude/rules/
git commit -m "docs: update rules for Phase 10 — OwnerFilter, remove AdminFilter refs"
```

---

## Execution Order

1. **Task 1** — Settings + .env + config tests (foundation)
2. **Task 2** — OwnerFilter (new filter, independent tests)
3. **Task 3** — admin_upload refactor + delete AdminSG (depends on Tasks 1-2)
4. **Task 4** — Cleanup verification (depends on all above)
5. **Task 5** — Rules update (final)

## Post-Work

After all tasks: `/lint` → `/test` → `/test-quality` → `/audit` → `/commit` → `/progress`
