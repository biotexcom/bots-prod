# Phase 47: Lifecycle → Router Events — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace `LifecycleManager` + hook classes with aiogram's built-in `router.startup()` / `router.shutdown()`. Each feature owns its lifecycle. main.py becomes clean.

**Architecture:** aiogram's `emit_startup()` propagates recursively through router tree. Each feature registers startup/shutdown in its `setup()`. Dishka container is shared via `dp["dishka_container"]` (Dishka middleware only injects during update handling, not startup). Dev hooks registered conditionally on dp level.

**Tech Stack:** aiogram 3.25+ (Router.startup/shutdown), Dishka (container via workflow_data), structlog

**Behavioral changes:**
- `NgrokHook` intentionally NOT migrated — already lives in FastAPI lifespan (`call_bot/api/main.py`) since Phase 45
- Redis flush now happens in debug mode regardless of seed presence (was: only if seeds existed). This is correct — dev always wants clean Redis

---

## File Structure

| Action | File | Responsibility |
|--------|------|---------------|
| Modify | `main.py` | Remove LifecycleManager, add `dp["dishka_container"]`, keep `create_dp()` |
| Modify | `call_bot/features/topic/__init__.py` | Add `router.startup()` (bot_info + menu) and `router.shutdown()` (delete menu) |
| Modify | `call_bot/features/trainee/__init__.py` | Add `router.startup()` (restore pollers) |
| Create | `call_bot/dev_hooks.py` | `register_dev_hooks()` — redis flush + seed managers |
| Delete | `libs/lifecycle.py` | Replaced by router events |
| Delete | `call_bot/prod/__init__.py` | Package removed |
| Delete | `call_bot/prod/hooks.py` | Logic moved to topic startup/shutdown |
| Delete | `call_bot/dev/__init__.py` | Package removed |
| Delete | `call_bot/dev/hooks.py` | Replaced by `call_bot/dev_hooks.py` |
| Delete | `tests/libs/test_lifecycle.py` | Tests for deleted LifecycleManager |
| Delete | `tests/prod/__init__.py`, `tests/prod/test_hooks.py` | Package removed |
| Delete | `tests/dev/__init__.py`, `tests/dev/test_hooks.py` | Package removed |
| Modify | `tests/test_main.py` | Remove broken `TestMain` class |
| Create | `tests/call_bot/test_dev_hooks.py` | Tests for `register_dev_hooks()` |
| Create | `tests/features/topic/test_lifecycle.py` | Tests for topic startup/shutdown |
| Create | `tests/features/trainee/test_lifecycle.py` | Tests for trainee startup |

---

### Task 1: Create dev_hooks.py with tests (TDD)

**Files:**
- Create: `call_bot/dev_hooks.py`
- Create: `tests/call_bot/test_dev_hooks.py`

- [ ] **Step 1: Write failing tests**

```python
# tests/call_bot/test_dev_hooks.py
"""Tests for dev lifecycle hooks."""

from typing import Any
from unittest.mock import AsyncMock, MagicMock

import pytest
from aiogram import Dispatcher
from aiogram.fsm.storage.memory import MemoryStorage


class TestRegisterDevHooks:
    def test_registers_startup_on_dp(self) -> None:
        from call_bot.dev_hooks import register_dev_hooks

        dp = Dispatcher(storage=MemoryStorage())
        initial_count = len(dp.startup.handlers)
        register_dev_hooks(dp, MagicMock(), MagicMock(), MagicMock())
        assert len(dp.startup.handlers) == initial_count + 1

    def test_registers_shutdown_on_dp(self) -> None:
        from call_bot.dev_hooks import register_dev_hooks

        dp = Dispatcher(storage=MemoryStorage())
        initial_count = len(dp.shutdown.handlers)
        register_dev_hooks(dp, MagicMock(), MagicMock(), MagicMock())
        assert len(dp.shutdown.handlers) == initial_count + 1


class TestDevStartup:
    @pytest.mark.asyncio
    async def test_flushes_redis(self) -> None:
        from call_bot.dev_hooks import register_dev_hooks

        storage = MagicMock()
        storage.redis.flushdb = AsyncMock()
        settings = MagicMock()
        settings.call.owner_telegram_id = None
        settings.call.trainee_telegram_id = None
        dp = Dispatcher(storage=MemoryStorage())
        register_dev_hooks(dp, storage, AsyncMock(), settings)

        await dp.emit_startup(bot=AsyncMock())
        storage.redis.flushdb.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_flushes_redis_even_without_seeds(self) -> None:
        """Redis is always flushed in debug mode, regardless of seeds."""
        from call_bot.dev_hooks import register_dev_hooks

        storage = MagicMock()
        storage.redis.flushdb = AsyncMock()
        settings = MagicMock()
        settings.call.owner_telegram_id = None
        settings.call.trainee_telegram_id = None
        dp = Dispatcher(storage=MemoryStorage())
        register_dev_hooks(dp, storage, AsyncMock(), settings)

        await dp.emit_startup(bot=AsyncMock())
        storage.redis.flushdb.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_seeds_managers_when_seeds_exist(self) -> None:
        from call_bot.dev_hooks import register_dev_hooks

        storage = MagicMock()
        storage.redis.flushdb = AsyncMock()
        mock_service = AsyncMock()
        container = AsyncMock()
        container.get = AsyncMock(return_value=mock_service)
        settings = MagicMock()
        settings.call.owner_telegram_id = 123
        settings.call.trainee_telegram_id = None

        dp = Dispatcher(storage=MemoryStorage())
        register_dev_hooks(dp, storage, container, settings)

        await dp.emit_startup(bot=AsyncMock())
        mock_service.seed_managers.assert_awaited_once()
        # Verify correct seeds passed
        seeds = mock_service.seed_managers.call_args[0][0]
        assert len(seeds) == 1
        assert seeds[0].telegram_id == 123


class TestDevShutdown:
    @pytest.mark.asyncio
    async def test_cleanup_and_flush(self) -> None:
        from call_bot.dev_hooks import register_dev_hooks

        storage = MagicMock()
        storage.redis.flushdb = AsyncMock()
        mock_service = AsyncMock()
        container = AsyncMock()
        container.get = AsyncMock(return_value=mock_service)
        settings = MagicMock()
        settings.call.owner_telegram_id = 123
        settings.call.trainee_telegram_id = None

        dp = Dispatcher(storage=MemoryStorage())
        register_dev_hooks(dp, storage, container, settings)

        await dp.emit_startup(bot=AsyncMock())  # seeds svc via nonlocal
        await dp.emit_shutdown(bot=AsyncMock())
        mock_service.cleanup.assert_awaited_once()
        # flushdb called twice: startup + shutdown
        assert storage.redis.flushdb.await_count == 2

    @pytest.mark.asyncio
    async def test_shutdown_does_not_crash_on_error(self) -> None:
        """Shutdown catches exceptions and continues."""
        from call_bot.dev_hooks import register_dev_hooks

        call_count = 0
        original_flushdb = AsyncMock()

        async def flushdb_side_effect() -> None:
            nonlocal call_count
            call_count += 1
            if call_count > 1:  # fail only on shutdown's flushdb
                raise ConnectionError("Redis down")

        storage = MagicMock()
        storage.redis.flushdb = AsyncMock(side_effect=flushdb_side_effect)
        settings = MagicMock()
        settings.call.owner_telegram_id = None
        settings.call.trainee_telegram_id = None

        dp = Dispatcher(storage=MemoryStorage())
        register_dev_hooks(dp, storage, AsyncMock(), settings)

        await dp.emit_startup(bot=AsyncMock())
        # Should not raise
        await dp.emit_shutdown(bot=AsyncMock())
```

- [ ] **Step 2: Run tests — verify they fail**

Run: `pytest tests/call_bot/test_dev_hooks.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'call_bot.dev_hooks'`

- [ ] **Step 3: Implement dev_hooks.py**

```python
# call_bot/dev_hooks.py
"""Dev lifecycle hooks — registered only when settings.debug is True."""

from __future__ import annotations

from typing import TYPE_CHECKING

import structlog

if TYPE_CHECKING:
    from aiogram import Bot, Dispatcher
    from aiogram.fsm.storage.redis import RedisStorage
    from dishka import AsyncContainer

    from call_bot.services.dev_load import DevLoadService
    from libs.config import Settings

logger = structlog.get_logger(__name__)


def register_dev_hooks(
    dp: Dispatcher,
    storage: RedisStorage,
    container: AsyncContainer,
    settings: Settings,
) -> None:
    """Register dev startup/shutdown on the dispatcher."""
    from call_bot.services.dev_load import build_manager_seeds

    seeds = build_manager_seeds(settings)
    svc: DevLoadService | None = None

    @dp.startup()
    async def dev_startup(bot: Bot, **_: object) -> None:
        nonlocal svc
        await storage.redis.flushdb()
        logger.info("redis_flushed", phase="startup")
        if seeds:
            from call_bot.services.dev_load import DevLoadService

            svc = await container.get(DevLoadService)
            await svc.seed_managers(seeds)
            logger.info("dev_managers_seeded", count=len(seeds))

    @dp.shutdown()
    async def dev_shutdown(bot: Bot, **_: object) -> None:
        try:
            if svc:
                await svc.cleanup()
                logger.info("dev_managers_cleaned")
            await storage.redis.flushdb()
            logger.info("redis_flushed", phase="shutdown")
        except Exception:
            logger.exception("dev_shutdown_error")
```

- [ ] **Step 4: Run tests — verify they pass**

Run: `pytest tests/call_bot/test_dev_hooks.py -v`
Expected: 7 passed

- [ ] **Step 5: Commit**

```bash
git add call_bot/dev_hooks.py tests/call_bot/test_dev_hooks.py
git commit -m "feat: add dev_hooks.py with register_dev_hooks() + tests"
```

---

### Task 2: Add startup/shutdown to topic feature (TDD)

**Files:**
- Modify: `call_bot/features/topic/__init__.py`
- Create: `tests/features/topic/test_lifecycle.py`

- [ ] **Step 1: Write failing tests**

```python
# tests/features/topic/test_lifecycle.py
"""Tests for topic feature startup/shutdown lifecycle."""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from aiogram import Dispatcher
from aiogram.exceptions import TelegramAPIError
from aiogram.fsm.storage.memory import MemoryStorage

_SETUP_BOT_INFO = "call_bot.features.topic.setup_bot_info"
_PROVIDE_MENU = "call_bot.features.topic.provide_menu"


class TestTopicStartup:
    @pytest.mark.asyncio
    async def test_calls_setup_bot_info(self) -> None:
        with (
            patch(_SETUP_BOT_INFO, new_callable=AsyncMock) as mock_info,
            patch(_PROVIDE_MENU, new_callable=AsyncMock, return_value=42),
        ):
            from call_bot.features.topic import setup

            router = setup()
            dp = Dispatcher(storage=MemoryStorage())
            dp.include_router(router)
            bot = AsyncMock()
            await dp.emit_startup(bot=bot)
            mock_info.assert_awaited_once_with(bot)

    @pytest.mark.asyncio
    async def test_calls_provide_menu(self) -> None:
        with (
            patch(_SETUP_BOT_INFO, new_callable=AsyncMock),
            patch(_PROVIDE_MENU, new_callable=AsyncMock, return_value=42) as mock_menu,
        ):
            from call_bot.features.topic import setup

            router = setup()
            dp = Dispatcher(storage=MemoryStorage())
            dp.include_router(router)
            await dp.emit_startup(bot=AsyncMock())
            mock_menu.assert_awaited_once()


class TestTopicShutdown:
    @pytest.mark.asyncio
    async def test_deletes_menu_message_with_correct_args(self) -> None:
        from libs.config import get_settings

        settings = get_settings()
        with (
            patch(_SETUP_BOT_INFO, new_callable=AsyncMock),
            patch(_PROVIDE_MENU, new_callable=AsyncMock, return_value=42),
        ):
            from call_bot.features.topic import setup

            router = setup()
            dp = Dispatcher(storage=MemoryStorage())
            dp.include_router(router)
            bot = AsyncMock()
            await dp.emit_startup(bot=bot)
            await dp.emit_shutdown(bot=bot)
            bot.delete_message.assert_awaited_once_with(
                settings.call.topic_group_id, 42,
            )

    @pytest.mark.asyncio
    async def test_shutdown_suppresses_telegram_error(self) -> None:
        with (
            patch(_SETUP_BOT_INFO, new_callable=AsyncMock),
            patch(_PROVIDE_MENU, new_callable=AsyncMock, return_value=42),
        ):
            from call_bot.features.topic import setup

            router = setup()
            dp = Dispatcher(storage=MemoryStorage())
            dp.include_router(router)
            bot = AsyncMock()
            bot.delete_message.side_effect = TelegramAPIError(
                method=MagicMock(), message="msg not found",
            )
            await dp.emit_startup(bot=bot)
            await dp.emit_shutdown(bot=bot)  # should not raise

    @pytest.mark.asyncio
    async def test_shutdown_skips_when_no_menu(self) -> None:
        with (
            patch(_SETUP_BOT_INFO, new_callable=AsyncMock),
            patch(_PROVIDE_MENU, new_callable=AsyncMock, return_value=None),
        ):
            from call_bot.features.topic import setup

            router = setup()
            dp = Dispatcher(storage=MemoryStorage())
            dp.include_router(router)
            bot = AsyncMock()
            await dp.emit_startup(bot=bot)
            await dp.emit_shutdown(bot=bot)
            bot.delete_message.assert_not_awaited()
```

- [ ] **Step 2: Run tests — verify they fail**

Run: `pytest tests/features/topic/test_lifecycle.py -v`
Expected: FAIL — `setup_bot_info` not imported in `topic/__init__.py`

- [ ] **Step 3: Implement topic startup/shutdown**

Add imports to `call_bot/features/topic/__init__.py`:
```python
import contextlib
import structlog
from aiogram import Bot, Router
from aiogram.exceptions import TelegramAPIError
from call_bot.features.topic.provide_menu import provide_menu
from libs.bot_info import setup_bot_info
```

Add `logger = structlog.get_logger(__name__)` after imports.

Add before `return router`:
```python
    # --- Lifecycle ---
    menu_msg_id: int | None = None

    @router.startup()
    async def on_startup(bot: Bot, **_: object) -> None:
        nonlocal menu_msg_id
        await setup_bot_info(bot)
        logger.info("bot_info_set")
        menu_msg_id = await provide_menu(bot)
        logger.info("topic_startup_complete", menu_msg_id=menu_msg_id)

    @router.shutdown()
    async def on_shutdown(bot: Bot, **_: object) -> None:
        if not menu_msg_id or not settings.call.topic_group_id:
            return
        try:
            await bot.delete_message(settings.call.topic_group_id, menu_msg_id)
            logger.info("menu_message_deleted", msg_id=menu_msg_id)
        except TelegramAPIError:
            logger.debug("menu_message_delete_failed", msg_id=menu_msg_id)
        except Exception:
            logger.exception("topic_shutdown_error")

    return router
```

Note: removed nested `contextlib.suppress` + outer try/except. Now: guard clause for early return, single try with specific `TelegramAPIError` catch (debug log, not error), then general `Exception` catch for unexpected errors.

- [ ] **Step 4: Run tests — verify they pass**

Run: `pytest tests/features/topic/test_lifecycle.py -v`
Expected: 5 passed

- [ ] **Step 5: Commit**

```bash
git add call_bot/features/topic/__init__.py tests/features/topic/test_lifecycle.py
git commit -m "feat: topic startup/shutdown via router.startup() + tests"
```

---

### Task 3: Add startup to trainee feature (TDD)

**Files:**
- Modify: `call_bot/features/trainee/__init__.py`
- Create: `tests/features/trainee/test_lifecycle.py`

- [ ] **Step 1: Write failing test**

```python
# tests/features/trainee/test_lifecycle.py
"""Tests for trainee feature startup lifecycle."""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from aiogram import Dispatcher
from aiogram.fsm.storage.memory import MemoryStorage


class TestTraineeStartup:
    @pytest.mark.asyncio
    async def test_restores_active_pollers(self) -> None:
        mock_poller = AsyncMock()
        mock_container = AsyncMock()
        mock_container.get = AsyncMock(return_value=mock_poller)

        from call_bot.features.trainee import setup

        router = setup()
        dp = Dispatcher(storage=MemoryStorage())
        dp["dishka_container"] = mock_container
        dp.include_router(router)

        await dp.emit_startup(bot=AsyncMock())
        mock_poller.restore_active_pollers.assert_awaited_once()
```

- [ ] **Step 2: Run test — verify it fails**

Run: `pytest tests/features/trainee/test_lifecycle.py -v`
Expected: FAIL — no startup registered on trainee router

- [ ] **Step 3: Implement trainee startup**

Add imports to `call_bot/features/trainee/__init__.py`:
```python
import structlog
from aiogram import Dispatcher
from dishka import AsyncContainer
```

Add `logger = structlog.get_logger(__name__)` after imports.

Add before `return router`:
```python
    # --- Lifecycle ---
    @router.startup()
    async def on_startup(dispatcher: Dispatcher, **_: object) -> None:
        from call_bot.services.call_poller import CallPollerService

        container: AsyncContainer = dispatcher["dishka_container"]
        poller = await container.get(CallPollerService)
        await poller.restore_active_pollers()
        logger.info("trainee_startup_complete")
```

Note: `dispatcher` typed as `Dispatcher` (not `object`) — avoids `type: ignore`.

- [ ] **Step 4: Run test — verify it passes**

Run: `pytest tests/features/trainee/test_lifecycle.py -v`
Expected: 1 passed

- [ ] **Step 5: Run existing trainee tests (no regression)**

Run: `pytest tests/features/trainee/ -v`
Expected: all pass

- [ ] **Step 6: Commit**

```bash
git add call_bot/features/trainee/__init__.py tests/features/trainee/test_lifecycle.py
git commit -m "feat: trainee startup via router.startup() — restore pollers + test"
```

---

### Task 4: Simplify main.py

**Files:**
- Modify: `main.py`

- [ ] **Step 1: Rewrite main.py**

```python
"""Call-bot entry point."""

import asyncio

import sentry_sdk
import structlog
from aiogram import Bot, Dispatcher
from aiogram.fsm.storage.base import BaseStorage
from aiogram.fsm.storage.redis import RedisStorage
from aiogram.fsm.strategy import FSMStrategy
from dishka import make_async_container
from dishka.integrations.aiogram import setup_dishka

from call_bot.features import auto_discover
from call_bot.providers import get_all_providers
from libs.config import get_settings
from libs.logging_config import setup_logging
from libs.middleware import get_global_middleware
from libs.providers import get_libs_providers

logger = structlog.get_logger(__name__)


def create_dp(storage: BaseStorage) -> Dispatcher:
    """Build Dispatcher with middleware and routers."""
    dp = Dispatcher(storage=storage, fsm_strategy=FSMStrategy.USER_IN_TOPIC)
    for mw in get_global_middleware():
        dp.update.outer_middleware(mw)
    for router in auto_discover():
        dp.include_router(router)
    return dp


async def main() -> None:
    """Initialize and start the bot (polling only, webhook API is separate)."""
    settings = get_settings()
    setup_logging(json_logs=not settings.debug)
    if settings.sentry_dsn:
        sentry_sdk.init(
            dsn=settings.sentry_dsn,
            environment="development" if settings.debug else "production",
            send_default_pii=False,
        )
    logger.info("bot_starting")

    container = make_async_container(*get_libs_providers(), *get_all_providers())
    storage = await container.get(RedisStorage)
    bot = await container.get(Bot)
    logger.info("redis_connected", url=settings.redis_url)

    dp = create_dp(storage=storage)
    dp["dishka_container"] = container
    setup_dishka(container=container, router=dp, auto_inject=True)

    if settings.debug:
        from call_bot.dev_hooks import register_dev_hooks

        register_dev_hooks(dp, storage, container, settings)

    try:
        await dp.start_polling(bot)
    finally:
        for coro, label in [
            (container.close(), "container_close"),
            (bot.session.close(), "bot_session_close"),
        ]:
            try:
                await coro
            except Exception:
                logger.exception("shutdown_error", step=label)
        logger.info("bot_stopped")


if __name__ == "__main__":
    asyncio.run(main())
```

- [ ] **Step 2: Run create_dp tests**

Run: `pytest tests/test_main.py::TestCreateDispatcher -v`
Expected: 4 passed

- [ ] **Step 3: Commit**

```bash
git add main.py
git commit -m "refactor: simplify main.py — remove LifecycleManager, use router events"
```

---

### Task 5: Delete old files + clean up tests

**Files:**
- Delete: `libs/lifecycle.py`, `call_bot/prod/`, `call_bot/dev/__init__.py`, `call_bot/dev/hooks.py`
- Delete: `tests/libs/test_lifecycle.py`, `tests/prod/`, `tests/dev/`
- Modify: `tests/test_main.py`

- [ ] **Step 1: Verify no remaining imports**

Run: `grep -r "from libs.lifecycle\|from call_bot.prod\|from call_bot.dev.hooks" --include="*.py" | grep -v docs/ | grep -v __pycache__ | grep -v .mypy_cache`
Expected: zero results

- [ ] **Step 2: Delete source files**

```bash
rm libs/lifecycle.py
rm -rf call_bot/prod/
rm call_bot/dev/__init__.py call_bot/dev/hooks.py
rmdir call_bot/dev/ 2>/dev/null || true
```

- [ ] **Step 3: Delete old test files**

```bash
rm tests/libs/test_lifecycle.py
rm -rf tests/prod/
rm -rf tests/dev/
```

- [ ] **Step 4: Remove broken TestMain from test_main.py**

Delete `TestMain` class from `tests/test_main.py` — it patches `main.setup_dialogs` and `main.run_webhook_server` which don't exist (broken since Phase 44).

- [ ] **Step 5: Run full test suite**

Run: `pytest tests/middleware/ tests/services/ tests/api/ tests/features/ tests/models/ tests/call_bot/ tests/test_main.py -q`
Expected: all pass

- [ ] **Step 6: Commit**

```bash
git add -u && git add tests/call_bot/ tests/features/topic/test_lifecycle.py tests/features/trainee/test_lifecycle.py
git commit -m "chore: delete LifecycleManager, prod/, dev/ hooks (replaced by router events)"
```

---

### Task 6: Update rules

**Files:**
- Modify: `.claude/rules/project-structure.md`
- Modify: `.claude/rules/main.md`
- Modify: `.claude/rules/handlers.md`
- Modify: `.claude/rules/dependency-injection.md`

- [ ] **Step 1: Update project-structure.md**

Remove `lifecycle.py` line. Remove `prod/` and `dev/` sections. Add:
```
  dev_hooks.py                   # register_dev_hooks() — dev startup/shutdown on dp (debug only)
```

- [ ] **Step 2: Update main.md**

Replace boot order:
```
## Boot order (CRITICAL)
1. `get_settings()` FIRST
2. `setup_logging(json_logs=not settings.debug)`
3. `sentry_sdk.init()` — conditional on `settings.sentry_dsn`
4. `make_async_container()` → resolve `RedisStorage`, `Bot`
5. `create_dp()` → `dp["dishka_container"] = container` → `setup_dishka()`
6. `register_dev_hooks()` — conditional on `settings.debug`
7. `dp.start_polling(bot)` — triggers `emit_startup()` recursively through all routers
```

Add section:
```
## Feature lifecycle (router.startup / router.shutdown)
- Each feature registers own startup/shutdown in `setup()` via `@router.startup()` / `@router.shutdown()`
- aiogram calls `emit_startup()` recursively through router tree at `start_polling()`
- Dishka container available via `dispatcher["dishka_container"]` (not auto-injected in startup)
- Shutdown handlers MUST handle own errors — aiogram does not catch exceptions per-handler
```

- [ ] **Step 3: Update handlers.md**

Add rule:
```
## Feature lifecycle
- Features register `@router.startup()` / `@router.shutdown()` in `setup()` for init/cleanup
- Topic: `setup_bot_info` + `provide_menu` at startup, delete menu at shutdown
- Trainee: `restore_active_pollers` at startup
- Dev: redis flush + seed at startup, cleanup + flush at shutdown (on dp, not sub-router)
```

- [ ] **Step 4: Update dependency-injection.md**

Add rule:
```
## Container in startup handlers
- `dp["dishka_container"] = container` in `main.py` — exposes container to `router.startup()` handlers
- Dishka middleware only injects during update handling, NOT during startup/shutdown events
- Startup handlers access via `dispatcher["dishka_container"]` kwarg
```

- [ ] **Step 5: Commit**

```bash
git add .claude/rules/
git commit -m "docs: update rules for router events lifecycle"
```

---

## Post-work

Full cycle: `/lint` → `/test` → `/test-quality` → `/audit` → `/commit` → `/progress`

## Rules to Update (Phase ↔ Rules sync)

| File | What changes |
|------|-------------|
| `.claude/rules/project-structure.md` | Remove `lifecycle.py`, `prod/`, `dev/`. Add `dev_hooks.py` |
| `.claude/rules/main.md` | New boot order, feature lifecycle section |
| `.claude/rules/handlers.md` | Feature lifecycle rule |
| `.claude/rules/dependency-injection.md` | Container in startup handlers rule |
| `.claude/rules/development-plan.md` | Phase 47 done |
