# Integration tests — handlers and repositories

## Contents

- [3. Integration: Handlers](#3-integration-handlers)
- [4. Integration: Repositories](#4-integration-repositories)

## 3. Integration: Handlers

### MockHolder + TestProvider (`tests/handlers/conftest.py`)

```python
"""Shared fixtures for handler integration tests (MockTelegramBot + Dishka)."""
from unittest.mock import AsyncMock, MagicMock

import pytest
from aiogram import Dispatcher
from aiogram.fsm.storage.memory import MemoryStorage
from dishka import Provider, Scope, make_async_container, provide
from dishka.integrations.aiogram import setup_dishka


class MockHolder:
    """Holds all mock dependencies, accessible by tests for setup/assertions."""

    def __init__(self) -> None:
        self.settings = MagicMock(spec=Settings)
        self.settings.group_id = -1009999999999

        self.contact_repo = AsyncMock(spec=ContactRepository)
        self.deal_repo = AsyncMock(spec=DealRepository)
        self.contact_service = AsyncMock(spec=ContactService)
        # ... one attribute per dependency


class TestProvider(Provider):
    """Dishka provider that returns mocks from MockHolder."""
    scope = Scope.APP

    def __init__(self, mocks: MockHolder) -> None:
        super().__init__()
        self._m = mocks

    @provide
    def settings(self) -> Settings:
        return self._m.settings

    @provide
    def contact_repo(self) -> ContactRepository:
        return self._m.contact_repo

    # ... one @provide per dependency


async def create_test_dispatcher(mocks: MockHolder) -> Dispatcher:
    """Create Dispatcher with routers and Dishka container (mock deps)."""
    dp = Dispatcher(storage=MemoryStorage())

    # Detach routers from previous Dispatcher (aiogram singletons)
    for r in [contact_router, deal_router, menu_router]:
        r._parent_router = None
    for r in [contact_router, deal_router, menu_router]:
        dp.include_router(r)

    container = make_async_container(TestProvider(mocks))
    setup_dishka(container=container, router=dp, auto_inject=True)
    await dp.emit_startup()
    return dp


@pytest.fixture
def mocks() -> MockHolder:
    """Fresh MockHolder for each test."""
    return MockHolder()
```

### Test example

```python
@pytest.mark.asyncio
async def test_start_command_shows_menu(mocks):
    # Arrange
    mocks.contact_repo.get_by_telegram_id.return_value = None
    dp = await create_test_dispatcher(mocks)

    async with MockTelegramBot(dp, user_id=12345) as bot:
        # Act
        await bot.send_message("/start")

        # Assert
        bot.assert_message_contains("Welcome")
        bot.assert_keyboard_has_button("Create contact")
```

**Key patterns:**
- `MockHolder` centralizes all mocks — tests access `mocks.contact_repo` for setup/assertions
- `TestProvider` wraps MockHolder for Dishka injection
- `create_test_dispatcher()` mirrors real app's router order
- MockTelegramBot simulates user, captures bot responses via ChatState
- Detach routers (`_parent_router = None`) because aiogram routers are module singletons

---

## 4. Integration: Repositories

### conftest.py (`tests/repositories/conftest.py`)

```python
@pytest.fixture(autouse=True)
async def auto_cleanup_db(cleanup_db):
    """Automatically clean database before/after each repo test."""
    yield
```

Root conftest provides shared infrastructure:

```python
# tests/conftest.py

@pytest.fixture
async def db(settings: Settings) -> DbClient:
    """Create the project's async DB client from its test env file."""
    return await make_db_client(settings.database_test_url)


async def delete_all(db: DbClient) -> None:
    """Delete all test data — CHILD tables first, FK order matters."""
    for table in ("deals", "contacts", "managers"):
        await db.delete_all(table)


@pytest.fixture
async def cleanup_db(db: DbClient):
    """Clean all test data before and after each test.
    NOT autouse — per-directory conftest activates it."""
    await delete_all(db)
    yield
    await delete_all(db)


# ── Test data helpers ────────────────────────────────────────────────────────

async def create_test_manager(db: DbClient, **overrides) -> Manager:
    data = {"telegram_id": 7172139170, "name": "Test Manager", "is_active": True, **overrides}
    return Manager(**await db.insert("managers", data))

async def create_test_contact(db: DbClient, manager_id: int, **overrides) -> Contact:
    data = {"name": "Test Contact", "manager_id": manager_id, **overrides}
    return Contact(**await db.insert("contacts", data))
```

### Test example

```python
@pytest.mark.asyncio
async def test_get_contact_by_id(contact_repository, db):
    # Arrange — real DB insert
    manager = await create_test_manager(db)
    contact = await create_test_contact(db, manager_id=manager.id)

    # Act
    result = await contact_repository.get_by_id(contact.id)

    # Assert — real Pydantic model from DB
    assert result is not None
    assert result.id == contact.id
    assert result.name == "Test Contact"
```

**Key patterns:**
- The project's real DB from its test env file — no mocks
- `cleanup_db` deletes in FK-dependency order (children first)
- `auto_cleanup_db` autouse in per-directory conftest
- `create_test_*()` helpers return real model instances
- Assert on Pydantic model fields, not raw dicts

---
