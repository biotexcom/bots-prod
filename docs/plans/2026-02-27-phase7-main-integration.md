# Phase 7: main.py + Integration — Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Create `main.py` — the entry point that wires all existing components (logging, DI, middleware, routers, dialogs) into a runnable bot. Add `debug` field to Settings and `get_all_routers()` auto-discovery.

**Architecture:** Single `main()` async function that initializes everything in the correct order per architecture plan section 16. `get_all_routers()` auto-discovers handler routers via `pkgutil`. `Settings.debug` controls JSON vs console logging. `Dispatcher` gets `MemoryStorage` (required by aiogram-dialog). Middleware registered as outer middleware on `dp.update`. Dishka container closes via `dp.shutdown.register()`.

**Tech Stack:** aiogram 3.25+, aiogram-dialog 2.5+, Dishka 1.8+, structlog, Python 3.13+

---

### Task 1: Add `debug` field to Settings

**Files:**
- Modify: `call_bot/config.py`
- Modify: `.env.example`
- Modify: `.env.test` (add `DEBUG=true`)
- Test: `tests/test_config.py`

**Step 1: Write the failing tests**

Add to `tests/test_config.py`:

```python
def test_debug_defaults_to_false(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("BOT_TOKEN", "tok")
    monkeypatch.setenv("SUPABASE_URL", "http://x")
    monkeypatch.setenv("SUPABASE_KEY", "key")
    monkeypatch.setenv("ADMIN_IDS", "[1]")
    monkeypatch.setenv("MANAGER_IDS", "[2]")
    monkeypatch.delenv("DEBUG", raising=False)
    s = Settings(_env_file=None)  # type: ignore[call-arg]
    assert s.debug is False


def test_debug_true_from_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("BOT_TOKEN", "tok")
    monkeypatch.setenv("SUPABASE_URL", "http://x")
    monkeypatch.setenv("SUPABASE_KEY", "key")
    monkeypatch.setenv("ADMIN_IDS", "[1]")
    monkeypatch.setenv("MANAGER_IDS", "[2]")
    monkeypatch.setenv("DEBUG", "true")
    s = Settings(_env_file=None)  # type: ignore[call-arg]
    assert s.debug is True
```

**Step 2: Run tests to verify they fail**

Run: `pytest tests/test_config.py::test_debug_defaults_to_false tests/test_config.py::test_debug_true_from_env -v`
Expected: FAIL — `Settings.__init__() got an unexpected keyword argument` or `has no attribute 'debug'`

**Step 3: Implement**

In `call_bot/config.py`, add field to `Settings`:

```python
debug: bool = False
```

In `.env.test`, add line:

```
DEBUG=true
```

In `.env.example`, add line:

```
DEBUG=
```

**Step 4: Run tests to verify they pass**

Run: `pytest tests/test_config.py -v`
Expected: PASS (all config tests)

**Step 5: Commit**

```bash
git add call_bot/config.py .env.example tests/test_config.py
git commit -m "feat: add debug field to Settings for log format control"
```

---

### Task 2: Implement `get_all_routers()` auto-discovery

**Files:**
- Modify: `call_bot/handlers/__init__.py`
- Modify: `call_bot/handlers/admin/__init__.py`
- Modify: `call_bot/handlers/manager/__init__.py`
- Test: `tests/handlers/test_discovery.py`

**Step 1: Write the failing tests**

```python
# tests/handlers/test_discovery.py
"""Tests for handler auto-discovery via get_all_routers()."""

from aiogram import Router

from call_bot.handlers import get_all_routers


class TestGetAllRouters:
    def test_returns_list(self) -> None:
        routers = get_all_routers()
        assert isinstance(routers, list)

    def test_all_items_are_routers(self) -> None:
        routers = get_all_routers()
        for r in routers:
            assert isinstance(r, Router)

    def test_finds_both_routers(self) -> None:
        routers = get_all_routers()
        names = [r.name for r in routers]
        assert "admin" in names
        assert "trainee" in names

    def test_exactly_two_routers(self) -> None:
        routers = get_all_routers()
        assert len(routers) == 2
```

**Step 2: Run tests to verify they fail**

Run: `pytest tests/handlers/test_discovery.py -v`
Expected: FAIL — `ImportError: cannot import name 'get_all_routers'`

**Step 3: Implement**

`call_bot/handlers/admin/__init__.py`:
```python
"""Admin handlers package."""

from call_bot.handlers.admin.upload import admin_router as router

__all__ = ["router"]
```

`call_bot/handlers/manager/__init__.py`:
```python
"""Manager handlers package."""

from call_bot.handlers.manager.start import manager_router as router

__all__ = ["router"]
```

`call_bot/handlers/__init__.py`:
```python
"""Handler auto-discovery — finds all routers in handler subpackages."""

import importlib
import pkgutil
from pathlib import Path

from aiogram import Router


def get_all_routers() -> list[Router]:
    """Auto-discover routers from handler subpackages.

    Each subpackage must export a ``router`` attribute of type ``Router``.
    """
    routers: list[Router] = []
    package_path = str(Path(__file__).parent)

    for module_info in pkgutil.iter_modules([package_path]):
        if not module_info.ispkg:
            continue
        module = importlib.import_module(f".{module_info.name}", __package__)
        router = getattr(module, "router", None)
        if isinstance(router, Router):
            routers.append(router)

    return routers
```

**Step 4: Run tests to verify they pass**

Run: `pytest tests/handlers/test_discovery.py -v`
Expected: PASS (4 tests)

**Step 5: Commit**

```bash
git add call_bot/handlers/__init__.py call_bot/handlers/admin/__init__.py call_bot/handlers/trainee/__init__.py tests/handlers/test_discovery.py
git commit -m "feat: add get_all_routers() auto-discovery for handler subpackages"
```

---

### Task 3: Create `main.py` entry point

**Files:**
- Create: `main.py`
- Test: `tests/test_main.py`

**Step 1: Write the failing tests**

```python
# tests/test_main.py
"""Tests for main.py — bot entry point wiring."""

from collections.abc import Iterator
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from aiogram import Dispatcher

from call_bot.dialogs.manager import manager_dialog
from call_bot.handlers.admin.upload import admin_router
from call_bot.handlers.manager.start import manager_router


@pytest.fixture(autouse=True)
def _detach_routers() -> Iterator[None]:
    """Detach routers after each test so they can be reattached."""
    yield
    manager_dialog._parent_router = None
    manager_router._parent_router = None
    admin_router._parent_router = None


class TestCreateDispatcher:
    """Test that create_dp() builds a correctly wired Dispatcher."""

    def test_returns_dispatcher(self) -> None:
        from main import create_dp

        dp = create_dp()
        assert isinstance(dp, Dispatcher)

    def test_has_memory_storage(self) -> None:
        from aiogram.fsm.storage.memory import MemoryStorage

        from main import create_dp

        dp = create_dp()
        assert isinstance(dp.storage, MemoryStorage)

    def test_includes_manager_dialog(self) -> None:
        from main import create_dp

        dp = create_dp()
        router_names = [r.name for r in dp.chain_tail]
        assert any("trainee" in (name or "") for name in router_names)

    def test_includes_admin_router(self) -> None:
        from main import create_dp

        dp = create_dp()
        router_names = [r.name for r in dp.chain_tail]
        assert "admin" in router_names

    def test_includes_manager_router(self) -> None:
        from main import create_dp

        dp = create_dp()
        router_names = [r.name for r in dp.chain_tail]
        assert "trainee" in router_names

    def test_has_outer_middleware(self) -> None:
        from main import create_dp

        dp = create_dp()
        assert len(dp.update.outer_middleware) >= 2


class TestCreateContainer:
    @pytest.mark.asyncio
    async def test_provides_settings(self) -> None:
        from dishka import AsyncContainer

        from call_bot.config import Settings
        from main import create_container

        container = create_container()
        assert isinstance(container, AsyncContainer)
        async with container() as req:
            settings = await req.get(Settings)
            assert isinstance(settings, Settings)
        await container.close()

    @pytest.mark.asyncio
    async def test_provides_batch_service(self) -> None:
        from call_bot.services.batch_service import BatchService
        from main import create_container

        container = create_container()
        async with container() as req:
            svc = await req.get(BatchService)
            assert isinstance(svc, BatchService)
        await container.close()


class TestMain:
    @pytest.mark.asyncio
    async def test_calls_start_polling(self) -> None:
        mock_dp = MagicMock(spec=Dispatcher)
        mock_dp.start_polling = AsyncMock()
        mock_dp.shutdown = MagicMock()
        mock_dp.shutdown.register = MagicMock()

        with (
            patch("main.create_dp", return_value=mock_dp),
            patch("main.create_container") as mock_container,
            patch("main.setup_dishka"),
            patch("main.setup_logging"),
            patch("main.Bot") as mock_bot_cls,
        ):
            mock_container.return_value = MagicMock()
            mock_container.return_value.close = AsyncMock()
            mock_bot_cls.return_value = MagicMock()

            from main import main

            await main()

            mock_dp.start_polling.assert_called_once()
```

**Step 2: Run tests to verify they fail**

Run: `pytest tests/test_main.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'main'`

**Step 3: Write the implementation**

```python
# main.py
"""Call-bot entry point — wires all components and starts polling."""

import asyncio

import structlog
from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram_dialog import setup_dialogs
from dishka import AsyncContainer, make_async_container
from dishka.integrations.aiogram import setup_dishka

from call_bot.config import get_settings
from call_bot.dialogs.manager import manager_dialog
from call_bot.handlers import get_all_routers
from call_bot.logging_config import setup_logging
from call_bot.middlewares.error_handler import TelegramErrorMiddleware
from call_bot.middlewares.logging_context import LoggingContextMiddleware
from call_bot.providers.infra_provider import InfraProvider
from call_bot.providers.service_provider import ServiceProvider

logger = structlog.get_logger(__name__)


def create_container() -> AsyncContainer:
    """Build Dishka async container with all providers."""
    return make_async_container(
        InfraProvider(),
        ServiceProvider(),
    )


def create_dp() -> Dispatcher:
    """Build Dispatcher with middleware, routers, and dialog setup.

    Order:
    1. Middleware: error → logging (outer, on dp.update)
    2. Routers: dialog first, then auto-discovered handlers
    3. setup_dialogs() after all routers
    """
    dp = Dispatcher(storage=MemoryStorage())

    dp.update.outer_middleware(TelegramErrorMiddleware())
    dp.update.outer_middleware(LoggingContextMiddleware())

    dp.include_router(manager_dialog)
    for router in get_all_routers():
        dp.include_router(router)

    setup_dialogs(dp)

    return dp


async def main() -> None:
    """Initialize and start the bot."""
    settings = get_settings()
    setup_logging(json_logs=not settings.debug)

    logger.info("bot_starting")

    dp = create_dp()
    container = create_container()

    setup_dishka(container=container, router=dp, auto_inject=True)
    dp.shutdown.register(container.close)

    bot = Bot(
        token=settings.bot_token,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )

    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
```

**Step 4: Run tests to verify they pass**

Run: `pytest tests/test_main.py -v`
Expected: PASS (all 9 tests)

**Step 5: Commit**

```bash
git add main.py tests/test_main.py
git commit -m "feat: add main.py entry point wiring all components"
```

---

### Task 4: Integration smoke test — full stack with MockTelegramBot

**Files:**
- Create: `tests/test_integration_smoke.py`

**Step 1: Write the integration test**

```python
# tests/test_integration_smoke.py
"""Smoke tests — full bot wiring with MockTelegramBot."""

from collections.abc import AsyncIterator, Iterator
from datetime import UTC, datetime
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
import pytest_asyncio
from aiogram import Dispatcher
from dishka import Provider, Scope, make_async_container, provide
from dishka.integrations.aiogram import setup_dishka

from call_bot.dialogs.manager import manager_dialog
from call_bot.handlers.admin.upload import admin_router
from call_bot.handlers.manager.start import manager_router
from call_bot.models.contact import Contact
from call_bot.services.batch_service import BatchService
from call_bot.services.call_result_service import CallResultService
from call_bot.services.import_service import ImportService
from call_bot.services.protocols import ContactReader
from call_bot.services.results import ImportResult
from main import create_dp
from tests.mock_server import MockTelegramBot

ADMIN_ID = 123456789


class MockHolder:
    def __init__(self) -> None:
        self.batch_service = AsyncMock(spec=BatchService)
        self.call_result_service = AsyncMock(spec=CallResultService)
        self.contact_reader = AsyncMock(spec=ContactReader)
        self.import_service = AsyncMock(spec=ImportService)


class _MockProvider(Provider):
    scope = Scope.REQUEST

    def __init__(self, holder: MockHolder) -> None:
        super().__init__()
        self._holder = holder

    @provide
    def batch_service(self) -> BatchService:
        return self._holder.batch_service

    @provide
    def call_result_service(self) -> CallResultService:
        return self._holder.call_result_service

    @provide
    def contact_reader(self) -> ContactReader:
        return self._holder.contact_reader

    @provide
    def import_service(self) -> ImportService:
        return self._holder.import_service


def _make_contact(contact_id: int, phone: str, name: str) -> Contact:
    now = datetime.now(UTC)
    return Contact(
        id=contact_id, phone=phone, name=name, created_at=now, updated_at=now,
    )


@pytest.fixture
def holder() -> MockHolder:
    return MockHolder()


@pytest.fixture(autouse=True)
def _mock_settings():  # type: ignore[no-untyped-def]
    settings = MagicMock()
    settings.admin_ids = [ADMIN_ID]
    with patch("call_bot.filters.roles.get_settings", return_value=settings):
        yield


@pytest.fixture(autouse=True)
def _detach_routers() -> Iterator[None]:
    yield
    manager_dialog._parent_router = None
    manager_router._parent_router = None
    admin_router._parent_router = None


@pytest_asyncio.fixture
async def dp(holder: MockHolder) -> AsyncIterator[Dispatcher]:
    dp = create_dp()
    container = make_async_container(_MockProvider(holder))
    setup_dishka(container=container, router=dp, auto_inject=True)
    yield dp
    await container.close()


class TestManagerFlow:
    @pytest.mark.asyncio
    async def test_start_shows_contacts(
        self, dp: Dispatcher, holder: MockHolder,
    ) -> None:
        holder.batch_service.get_batch.return_value = [
            _make_contact(1, "+79001111111", "Anna"),
        ]

        async with MockTelegramBot(dp) as bot:
            await bot.send_message("/start")
            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None


class TestAdminFlow:
    @pytest.mark.asyncio
    async def test_upload_csv_full_flow(
        self, dp: Dispatcher, holder: MockHolder,
    ) -> None:
        holder.import_service.import_csv.return_value = ImportResult(
            total=10, imported=10, skipped=0, errors=[],
        )

        async with MockTelegramBot(dp, user_id=ADMIN_ID) as bot:
            await bot.send_message("/upload")
            await bot.send_document(
                file_name="contacts.csv",
                mime_type="text/csv",
            )
            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            assert "10" in last.text
```

**Step 2: Run tests**

Run: `pytest tests/test_integration_smoke.py -v`
Expected: PASS (2 tests)

**Step 3: Commit**

```bash
git add tests/test_integration_smoke.py
git commit -m "test: add integration smoke tests for full bot wiring"
```

---

### Task 5: Post-work command sequence

1. `/lint` — ruff + mypy + PyCharm diagnostics, fix all issues
2. `/test` — run all tests, fix failures
3. `/test-quality` — hypothesis + mutmut
4. `/audit` — complexity, dead code, security, typing, error handling
5. `/commit` — final commit
6. `/progress` — update PROGRESS.md

---

### Task 6: Update architecture rules

**Files:**
- Modify: `.claude/rules/development-plan.md` — mark Phase 7 as done
- Modify: `.claude/rules/architecture.md` — add final project structure note
