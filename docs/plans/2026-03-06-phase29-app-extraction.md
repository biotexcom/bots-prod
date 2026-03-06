# Phase 29: App Extraction + Two Entry Points

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Extract bot assembly from `main.py` into `call_bot/app/`. Two entry points: `main.py` (prod) and `main_dev.py` (dev). Zero business logic in main files. Remove dead `Settings.debug`.

**Architecture:** Factory functions in `call_bot/app/` create bot components (dispatcher, bot, container) and manage lifecycle (startup/shutdown). Entry points wire factories together — prod is minimal, dev adds seeds/ngrok/cleanup. No classes needed — pure functions + one frozen dataclass (`DevState`).

**Tech Stack:** aiogram 3.x, dishka, structlog, pydantic-settings

---

## Task 1: Create `call_bot/app/` core — dispatcher, bot, container

**Files:**
- Create: `call_bot/app/__init__.py`
- Create: `call_bot/app/dispatcher.py`
- Create: `call_bot/app/bot.py`
- Create: `call_bot/app/container.py`
- Create: `tests/app/__init__.py`
- Create: `tests/app/test_dispatcher.py`

**Step 1: Create `call_bot/app/dispatcher.py`**

```python
"""Dispatcher factory — middleware + routers, no dialog setup."""

from aiogram import Dispatcher
from aiogram.fsm.storage.base import BaseStorage
from aiogram.fsm.strategy import FSMStrategy

from call_bot.features import auto_discover
from call_bot.middleware import get_global_middleware


def create_dispatcher(storage: BaseStorage) -> Dispatcher:
    """Build Dispatcher with middleware and routers (no dialog setup)."""
    dp = Dispatcher(
        storage=storage,
        fsm_strategy=FSMStrategy.USER_IN_TOPIC,
    )
    for mw in get_global_middleware():
        dp.update.outer_middleware(mw)
    for router in auto_discover():
        dp.include_router(router)
    return dp
```

Note: no `storage=None` default — caller decides (prod passes `RedisStorage`, tests pass `MemoryStorage`).

**Step 2: Create `call_bot/app/bot.py`**

```python
"""Bot factory — creates Bot instance with default properties."""

from aiogram import Bot
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode

from call_bot.config import Settings


def create_bot(settings: Settings) -> Bot:
    """Create Bot with HTML parse mode."""
    return Bot(
        token=settings.bot_token,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )
```

**Step 3: Create `call_bot/app/container.py`**

```python
"""DI container factory."""

from dishka import AsyncContainer, make_async_container

from call_bot.providers import get_all_providers


def create_container() -> AsyncContainer:
    """Create Dishka async container with all providers."""
    return make_async_container(*get_all_providers())
```

**Step 4: Create `call_bot/app/__init__.py`**

Re-exports only — no logic.

```python
"""App assembly — factory functions for bot components."""

from call_bot.app.bot import create_bot
from call_bot.app.container import create_container
from call_bot.app.dispatcher import create_dispatcher

__all__ = [
    "create_bot",
    "create_container",
    "create_dispatcher",
]
```

Note: `on_startup` / `on_shutdown` added in Task 2 after `prod.py` is created.

**Step 5: Create `tests/app/__init__.py`** (empty)

**Step 6: Write tests — `tests/app/test_dispatcher.py`**

Adapted from existing `tests/test_main.py::TestCreateDispatcher` + `TestStorageDestiny`.

```python
"""Tests for call_bot.app.dispatcher — create_dispatcher()."""

from aiogram import Dispatcher
from aiogram.fsm.storage.base import StorageKey
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.fsm.strategy import FSMStrategy

from call_bot.app import create_dispatcher


class TestCreateDispatcher:
    def test_returns_dispatcher(self) -> None:
        dp = create_dispatcher(MemoryStorage())
        assert isinstance(dp, Dispatcher)

    def test_uses_provided_storage(self) -> None:
        storage = MemoryStorage()
        dp = create_dispatcher(storage)
        assert dp.storage is storage

    def test_fsm_strategy_user_in_topic(self) -> None:
        dp = create_dispatcher(MemoryStorage())
        assert dp.fsm_strategy == FSMStrategy.USER_IN_TOPIC

    def test_includes_trainee_router(self) -> None:
        dp = create_dispatcher(MemoryStorage())
        router_names = [r.name for r in dp.chain_tail]
        assert "trainee" in router_names

    def test_includes_topic_router(self) -> None:
        dp = create_dispatcher(MemoryStorage())
        router_names = [r.name for r in dp.chain_tail]
        assert "topic" in router_names

    def test_has_outer_middleware(self) -> None:
        dp = create_dispatcher(MemoryStorage())
        assert len(dp.update.outer_middleware) >= 2

    def test_storage_supports_destiny(self) -> None:
        """RedisStorage must use with_destiny=True for aiogram-dialog."""
        dp = create_dispatcher(MemoryStorage())
        key = StorageKey(
            bot_id=1, chat_id=1, user_id=1, destiny="aiogd:stack:main"
        )
        # MemoryStorage accepts any destiny — this verifies dp doesn't break
        dp.storage.key_builder.build(key, "data")
```

**Step 7: Run tests**

Run: `pytest tests/app/test_dispatcher.py -v`
Expected: all 7 PASS

**Step 8: Commit**

```
feat(app): extract create_dispatcher into call_bot/app/
```

---

## Task 2: Create `call_bot/app/prod.py` — startup/shutdown lifecycle

**Files:**
- Create: `call_bot/app/prod.py`
- Create: `tests/app/test_prod.py`
- Modify: `call_bot/app/__init__.py` — add `on_startup`, `on_shutdown` re-exports

**Step 1: Create `call_bot/app/prod.py`**

```python
"""Production lifecycle — startup and shutdown hooks."""

import structlog
from aiogram import Bot
from aiogram.exceptions import TelegramRetryAfter
from aiogram.fsm.storage.base import BaseStorage
from dishka import AsyncContainer

from call_bot.features.topic.provide_menu import provide_menu
from call_bot.templates.bot_description import BotDescriptionTemplates

logger = structlog.get_logger(__name__)


async def _setup_bot_info(bot: Bot) -> None:
    """Set bot name, description at startup; remove command menu.

    Suppresses TelegramRetryAfter — these are static values,
    hitting rate limit on restart is harmless.
    """
    try:
        await bot.set_my_name(BotDescriptionTemplates.bot_name())
        await bot.set_my_description(BotDescriptionTemplates.bot_description())
        await bot.set_my_short_description(
            BotDescriptionTemplates.short_description()
        )
        await bot.delete_my_commands()
    except TelegramRetryAfter as exc:
        logger.warning("bot_info_rate_limited", retry_after=exc.retry_after)


async def on_startup(bot: Bot) -> int | None:
    """Prod startup: send menu + set bot info. Returns menu message ID."""
    menu_msg_id = await provide_menu(bot)
    await _setup_bot_info(bot)
    logger.info("prod_startup_complete")
    return menu_msg_id


async def on_shutdown(container: AsyncContainer, storage: BaseStorage) -> None:
    """Prod shutdown: close DI container + storage."""
    await container.close()
    await storage.close()
    logger.info("prod_shutdown_complete")
```

**Step 2: Update `call_bot/app/__init__.py` — add re-exports**

```python
"""App assembly — factory functions for bot components."""

from call_bot.app.bot import create_bot
from call_bot.app.container import create_container
from call_bot.app.dispatcher import create_dispatcher
from call_bot.app.prod import on_shutdown, on_startup

__all__ = [
    "create_bot",
    "create_container",
    "create_dispatcher",
    "on_shutdown",
    "on_startup",
]
```

**Step 3: Write tests — `tests/app/test_prod.py`**

Adapted from existing `tests/test_main.py::TestSetupBotInfo`.

```python
"""Tests for call_bot.app.prod — startup/shutdown lifecycle."""

from unittest.mock import AsyncMock

import pytest
from aiogram.exceptions import TelegramRetryAfter

from call_bot.app.prod import _setup_bot_info, on_shutdown, on_startup


class TestSetupBotInfo:
    @pytest.mark.asyncio
    async def test_sets_bot_name(self) -> None:
        bot = AsyncMock()
        await _setup_bot_info(bot)
        bot.set_my_name.assert_called_once()
        assert bot.set_my_name.call_args[0][0] == "Call Bot"

    @pytest.mark.asyncio
    async def test_sets_description(self) -> None:
        bot = AsyncMock()
        await _setup_bot_info(bot)
        bot.set_my_description.assert_called_once()

    @pytest.mark.asyncio
    async def test_sets_short_description(self) -> None:
        bot = AsyncMock()
        await _setup_bot_info(bot)
        bot.set_my_short_description.assert_called_once()

    @pytest.mark.asyncio
    async def test_deletes_commands(self) -> None:
        bot = AsyncMock()
        await _setup_bot_info(bot)
        bot.delete_my_commands.assert_called_once()

    @pytest.mark.asyncio
    async def test_suppresses_rate_limit(self) -> None:
        bot = AsyncMock()
        bot.set_my_name.side_effect = TelegramRetryAfter(retry_after=30)
        await _setup_bot_info(bot)  # should not raise


class TestOnStartup:
    @pytest.mark.asyncio
    async def test_returns_menu_msg_id(self) -> None:
        bot = AsyncMock()
        with pytest.MonkeyPatch.context() as mp:
            mp.setattr(
                "call_bot.app.prod.provide_menu",
                AsyncMock(return_value=42),
            )
            result = await on_startup(bot)
        assert result == 42

    @pytest.mark.asyncio
    async def test_returns_none_when_no_menu(self) -> None:
        bot = AsyncMock()
        with pytest.MonkeyPatch.context() as mp:
            mp.setattr(
                "call_bot.app.prod.provide_menu",
                AsyncMock(return_value=None),
            )
            result = await on_startup(bot)
        assert result is None


class TestOnShutdown:
    @pytest.mark.asyncio
    async def test_closes_container_and_storage(self) -> None:
        container = AsyncMock()
        storage = AsyncMock()
        await on_shutdown(container, storage)
        container.close.assert_awaited_once()
        storage.close.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_closes_container_before_storage(self) -> None:
        call_order: list[str] = []
        container = AsyncMock()
        storage = AsyncMock()
        container.close.side_effect = lambda: call_order.append("container")
        storage.close.side_effect = lambda: call_order.append("storage")
        await on_shutdown(container, storage)
        assert call_order == ["container", "storage"]
```

**Step 4: Run tests**

Run: `pytest tests/app/test_prod.py -v`
Expected: all 9 PASS

**Step 5: Commit**

```
feat(app): add prod lifecycle (on_startup, on_shutdown)
```

---

## Task 3: Create `call_bot/app/dev.py` — dev lifecycle

**Files:**
- Create: `call_bot/app/dev.py`
- Create: `tests/app/test_dev.py`

**Step 1: Create `call_bot/app/dev.py`**

```python
"""Dev lifecycle — seeds, ngrok, cleanup."""

import contextlib
from dataclasses import dataclass

import structlog
from aiogram import Bot
from aiogram.exceptions import TelegramAPIError
from aiogram.fsm.storage.redis import RedisStorage
from dishka import AsyncContainer

from call_bot.config import Settings
from call_bot.ngrok_tunnel import start_tunnel, stop_tunnel
from call_bot.services.dev_load import DevLoadService, ManagerSeed

logger = structlog.get_logger(__name__)


@dataclass(frozen=True, slots=True)
class DevState:
    """State shared between dev startup and shutdown."""

    bootstrap: DevLoadService | None
    seeds: list[ManagerSeed]


def _build_manager_seeds(settings: Settings) -> list[ManagerSeed]:
    """Build seed list from env variables. Empty if no IDs configured."""
    seeds: list[ManagerSeed] = []
    if settings.owner_telegram_id:
        seeds.append(
            ManagerSeed(
                telegram_id=settings.owner_telegram_id,
                name="Owner",
                role="owner",
            )
        )
    if settings.trainee_telegram_id:
        seeds.append(
            ManagerSeed(
                telegram_id=settings.trainee_telegram_id,
                name="Trainee",
                role="trainee",
            )
        )
    return seeds


async def dev_on_startup(
    bot: Bot,
    container: AsyncContainer,
    storage: RedisStorage,
    settings: Settings,
) -> DevState:
    """Dev startup: flush Redis, seed managers, start ngrok."""
    seeds = _build_manager_seeds(settings)
    bootstrap: DevLoadService | None = None

    if seeds:
        await storage.redis.flushdb()
        logger.info("redis_flushed", phase="startup")
        bootstrap = await container.get(DevLoadService)
        await bootstrap.seed_managers(seeds)

    if settings.ngrok_auth_token:
        start_tunnel(
            port=settings.webhook_port,
            auth_token=settings.ngrok_auth_token,
            domain=settings.ngrok_domain,
        )

    logger.info("dev_startup_complete")
    return DevState(bootstrap=bootstrap, seeds=seeds)


async def dev_on_shutdown(
    bot: Bot,
    state: DevState,
    storage: RedisStorage,
    settings: Settings,
    menu_msg_id: int | None,
) -> None:
    """Dev shutdown: stop ngrok, cleanup seeds, flush Redis, delete menu."""
    if settings.ngrok_auth_token:
        stop_tunnel()

    if state.bootstrap:
        await state.bootstrap.cleanup()
        await storage.redis.flushdb()
        logger.info("redis_flushed", phase="shutdown")

    if menu_msg_id and settings.owner_group_id:
        with contextlib.suppress(TelegramAPIError):
            await bot.delete_message(settings.owner_group_id, menu_msg_id)

    logger.info("dev_shutdown_complete")
```

**Step 2: Write tests — `tests/app/test_dev.py`**

```python
"""Tests for call_bot.app.dev — dev lifecycle."""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from call_bot.app.dev import DevState, _build_manager_seeds, dev_on_startup
from call_bot.services.dev_load import ManagerSeed


class TestBuildManagerSeeds:
    def test_both_ids_configured(self) -> None:
        settings = MagicMock(owner_telegram_id=111, trainee_telegram_id=222)
        seeds = _build_manager_seeds(settings)
        assert len(seeds) == 2
        assert seeds[0] == ManagerSeed(telegram_id=111, name="Owner", role="owner")
        assert seeds[1] == ManagerSeed(
            telegram_id=222, name="Trainee", role="trainee"
        )

    def test_owner_only(self) -> None:
        settings = MagicMock(owner_telegram_id=111, trainee_telegram_id=None)
        seeds = _build_manager_seeds(settings)
        assert len(seeds) == 1
        assert seeds[0].role == "owner"

    def test_no_ids(self) -> None:
        settings = MagicMock(owner_telegram_id=None, trainee_telegram_id=None)
        seeds = _build_manager_seeds(settings)
        assert seeds == []

    def test_trainee_only(self) -> None:
        settings = MagicMock(owner_telegram_id=None, trainee_telegram_id=333)
        seeds = _build_manager_seeds(settings)
        assert len(seeds) == 1
        assert seeds[0].role == "trainee"


class TestDevState:
    def test_frozen(self) -> None:
        state = DevState(bootstrap=None, seeds=[])
        with pytest.raises(AttributeError):
            state.bootstrap = MagicMock()  # type: ignore[misc]

    def test_slots(self) -> None:
        assert hasattr(DevState, "__slots__")


class TestDevOnStartup:
    @pytest.mark.asyncio
    async def test_no_seeds_no_flush(self) -> None:
        settings = MagicMock(
            owner_telegram_id=None,
            trainee_telegram_id=None,
            ngrok_auth_token=None,
        )
        storage = MagicMock()
        container = AsyncMock()

        state = await dev_on_startup(
            bot=AsyncMock(), container=container, storage=storage, settings=settings
        )

        assert state.bootstrap is None
        assert state.seeds == []
        storage.redis.flushdb.assert_not_called()

    @pytest.mark.asyncio
    async def test_with_seeds_flushes_and_seeds(self) -> None:
        settings = MagicMock(
            owner_telegram_id=111,
            trainee_telegram_id=None,
            ngrok_auth_token=None,
        )
        storage = MagicMock()
        storage.redis.flushdb = AsyncMock()
        bootstrap_mock = AsyncMock()
        container = AsyncMock()
        container.get.return_value = bootstrap_mock

        state = await dev_on_startup(
            bot=AsyncMock(), container=container, storage=storage, settings=settings
        )

        storage.redis.flushdb.assert_awaited_once()
        bootstrap_mock.seed_managers.assert_awaited_once()
        assert state.bootstrap is bootstrap_mock
        assert len(state.seeds) == 1

    @pytest.mark.asyncio
    async def test_starts_ngrok_when_configured(self) -> None:
        settings = MagicMock(
            owner_telegram_id=None,
            trainee_telegram_id=None,
            ngrok_auth_token="tok",
            webhook_port=8080,
            ngrok_domain="test.ngrok.dev",
        )

        with patch("call_bot.app.dev.start_tunnel") as mock_tunnel:
            await dev_on_startup(
                bot=AsyncMock(),
                container=AsyncMock(),
                storage=MagicMock(),
                settings=settings,
            )

        mock_tunnel.assert_called_once_with(
            port=8080, auth_token="tok", domain="test.ngrok.dev"
        )
```

**Step 3: Run tests**

Run: `pytest tests/app/test_dev.py -v`
Expected: all 9 PASS

**Step 4: Commit**

```
feat(app): add dev lifecycle (DevState, dev_on_startup/shutdown)
```

---

## Task 4: Rewrite entry points — `main.py` (prod) + `main_dev.py` (dev)

**Files:**
- Rewrite: `main.py`
- Create: `main_dev.py`

**Step 1: Rewrite `main.py` (prod)**

No dev imports, no seeds, no ngrok, `json_logs=True`.

```python
"""Production entry point — no dev imports, no seeds, no ngrok."""

import asyncio

import structlog
from aiogram.fsm.storage.base import DefaultKeyBuilder
from aiogram.fsm.storage.redis import RedisStorage
from aiogram_dialog import setup_dialogs
from dishka.integrations.aiogram import setup_dishka

import call_bot.app as call_app
from call_bot.config import get_settings
from call_bot.logging_config import setup_logging
from call_bot.services.protocols import WebhookResultWriter
from call_bot.webhook.server import create_webhook_app, run_webhook_server

logger = structlog.get_logger(__name__)


async def main() -> None:
    """Initialize and start the bot (production)."""
    settings = get_settings()
    setup_logging(json_logs=True)
    logger.info("bot_starting", mode="prod")

    storage = RedisStorage.from_url(
        settings.redis_url,
        key_builder=DefaultKeyBuilder(with_destiny=True),
    )
    bot = call_app.create_bot(settings)
    dp = call_app.create_dispatcher(storage)
    container = call_app.create_container()
    setup_dishka(container=container, router=dp, auto_inject=True)
    bg_factory = setup_dialogs(dp)

    # Composition root — OK per DI rules
    result_store = await container.get(WebhookResultWriter)
    webhook_app = create_webhook_app(
        webhook_secret=settings.unitalk_webhook_secret,
        bot=bot,
        bg_factory=bg_factory,
        result_store=result_store,
    )
    webhook_runner = await run_webhook_server(
        webhook_app, port=settings.webhook_port
    )
    logger.info("webhook_server_started", port=settings.webhook_port)

    dp.startup.register(lambda: call_app.on_startup(bot))
    dp.shutdown.register(lambda: call_app.on_shutdown(container, storage))

    try:
        await dp.start_polling(bot)
    finally:
        await webhook_runner.cleanup()
        logger.info("bot_stopped")


if __name__ == "__main__":
    asyncio.run(main())
```

**Step 2: Create `main_dev.py` (dev)**

Adds seeds, flushdb, ngrok, menu cleanup, `json_logs=False`.

```python
"""Development entry point — seeds, ngrok, Redis flush, menu cleanup."""

import asyncio

import structlog
from aiogram.fsm.storage.base import DefaultKeyBuilder
from aiogram.fsm.storage.redis import RedisStorage
from aiogram_dialog import setup_dialogs
from dishka.integrations.aiogram import setup_dishka

import call_bot.app as call_app
from call_bot.app.dev import DevState, dev_on_shutdown, dev_on_startup
from call_bot.config import get_settings
from call_bot.logging_config import setup_logging
from call_bot.services.protocols import WebhookResultWriter
from call_bot.webhook.server import create_webhook_app, run_webhook_server

logger = structlog.get_logger(__name__)


async def main() -> None:
    """Initialize and start the bot (development)."""
    settings = get_settings()
    setup_logging(json_logs=False)
    logger.info("bot_starting", mode="dev")

    storage = RedisStorage.from_url(
        settings.redis_url,
        key_builder=DefaultKeyBuilder(with_destiny=True),
    )
    bot = call_app.create_bot(settings)
    dp = call_app.create_dispatcher(storage)
    container = call_app.create_container()
    setup_dishka(container=container, router=dp, auto_inject=True)
    bg_factory = setup_dialogs(dp)

    # Composition root — OK per DI rules
    result_store = await container.get(WebhookResultWriter)
    webhook_app = create_webhook_app(
        webhook_secret=settings.unitalk_webhook_secret,
        bot=bot,
        bg_factory=bg_factory,
        result_store=result_store,
    )
    webhook_runner = await run_webhook_server(
        webhook_app, port=settings.webhook_port
    )
    logger.info("webhook_server_started", port=settings.webhook_port)

    dev_state: DevState | None = None
    menu_msg_id: int | None = None

    async def _startup() -> None:
        nonlocal dev_state, menu_msg_id
        dev_state = await dev_on_startup(bot, container, storage, settings)
        menu_msg_id = await call_app.on_startup(bot)

    async def _shutdown() -> None:
        if dev_state:
            await dev_on_shutdown(
                bot, dev_state, storage, settings, menu_msg_id
            )
        await call_app.on_shutdown(container, storage)

    dp.startup.register(_startup)
    dp.shutdown.register(_shutdown)

    try:
        await dp.start_polling(bot)
    finally:
        await webhook_runner.cleanup()
        logger.info("bot_stopped")


if __name__ == "__main__":
    asyncio.run(main())
```

**Step 3: Verify imports work**

Run: `python -c "import main; print('prod OK')"`
Run: `python -c "import main_dev; print('dev OK')"`
Expected: both print OK (no import errors)

**Step 4: Commit**

```
feat: rewrite main.py (prod) + create main_dev.py (dev)
```

---

## Task 5: Update all tests — new imports

**Files:**
- Delete: `tests/test_main.py`
- Modify: `tests/test_integration_smoke.py:30` — change import
- Modify: `tests/scenarios/test_manager_flow.py:38` — change import

**Step 1: Delete `tests/test_main.py`**

All functions tested by `tests/test_main.py` are now covered by:
- `TestCreateDispatcher` + `TestStorageDestiny` → `tests/app/test_dispatcher.py`
- `TestSetupBotInfo` → `tests/app/test_prod.py`
- `TestMain.test_calls_start_polling` — dropped; entry point is trivial wiring, individual functions are tested

**Step 2: Update `tests/test_integration_smoke.py` line 30**

Change:
```python
from main import create_dp
```
To:
```python
from call_bot.app import create_dispatcher
```

And update the `dp` fixture (line 116-122):
```python
@pytest_asyncio.fixture
async def dp(holder: MockHolder) -> AsyncIterator[Dispatcher]:
    dp = create_dispatcher(storage=MemoryStorage())
    setup_dialogs(dp)
    container = make_async_container(_MockProvider(holder))
    setup_dishka(container=container, router=dp, auto_inject=True)
    yield dp
    await container.close()
```

**Step 3: Update `tests/scenarios/test_manager_flow.py` line 38**

Change:
```python
from main import create_dp
```
To:
```python
from call_bot.app import create_dispatcher
```

And update the `dp` fixture (line 134-139):
```python
@pytest_asyncio.fixture
async def dp(holder: MockHolder) -> AsyncIterator[Dispatcher]:
    dp = create_dispatcher(storage=MemoryStorage())
    setup_dialogs(dp)
    container = make_async_container(_MockProvider(holder))
    setup_dishka(container=container, router=dp, auto_inject=True)
    yield dp
    await container.close()
```

**Step 4: Run full test suite**

Run: `pytest -x -v`
Expected: all tests PASS (737+ tests)

**Step 5: Commit**

```
refactor(tests): update imports from main.create_dp to call_bot.app.create_dispatcher
```

---

## Task 6: Remove `Settings.debug` + cleanup env files

**Files:**
- Modify: `call_bot/config.py:27` — delete `debug: bool = False`
- Modify: `tests/test_config.py:59-68` — delete 2 debug tests
- Modify: `.env` — remove `DEBUG=false`
- Modify: `.env.test` — remove `DEBUG=true`
- Modify: `.env.example` — remove `DEBUG=false`

**Step 1: Remove `debug` field from `call_bot/config.py`**

Delete line 27: `debug: bool = False`

**Step 2: Delete debug tests from `tests/test_config.py`**

Delete lines 59-68 (two test methods):
```python
    def test_debug_defaults_to_false(self, monkeypatch: pytest.MonkeyPatch) -> None:
        ...

    def test_debug_true_from_env(self, monkeypatch: pytest.MonkeyPatch) -> None:
        ...
```

**Step 3: Remove `DEBUG` from env files**

- `.env` — delete `DEBUG=false` line
- `.env.test` — delete `DEBUG=true` line, update comment about ngrok (remove "when DEBUG=true")
- `.env.example` — delete `DEBUG=false` line

**Step 4: Run tests**

Run: `pytest tests/test_config.py -v`
Expected: all remaining config tests PASS

Run: `pytest -x`
Expected: full suite PASS

**Step 5: Commit**

```
refactor: remove dead Settings.debug field
```

---

## Task 7: Update project rules

**Files:**
- Modify: `.claude/rules/project-structure.md` — add `app/` package, add `main_dev.py`
- Modify: `.claude/rules/handlers.md` — update `create_dp()` reference to `create_dispatcher()`
- Modify: `.claude/rules/dependency-injection.md` — composition root in main files, container creation in `app/container.py`
- Modify: `.claude/rules/testing.md` — update import path for `create_dispatcher`

**Step 1: Update `project-structure.md`**

Add to the file tree after `main.py`:
```
main.py                          # Prod entry point: json_logs=True, no seeds/ngrok
main_dev.py                      # Dev entry point: json_logs=False, seeds, ngrok, cleanup
call_bot/
  app/
    __init__.py                  # Re-exports: create_bot, create_container, create_dispatcher, on_startup, on_shutdown
    bot.py                       # create_bot(settings) -> Bot
    container.py                 # create_container() -> AsyncContainer
    dispatcher.py                # create_dispatcher(storage) -> Dispatcher (middleware + routers)
    prod.py                      # on_startup(bot), on_shutdown(container, storage), _setup_bot_info(bot)
    dev.py                       # DevState, _build_manager_seeds(), dev_on_startup(), dev_on_shutdown()
```

Update `main.py` description from current to new.

**Step 2: Update `handlers.md` rule #8**

Change: `FSMStrategy.USER_IN_TOPIC` — set on Dispatcher. `RedisStorage.from_url(settings.redis_url)` in `create_dp()`
To: `FSMStrategy.USER_IN_TOPIC` — set on Dispatcher. `RedisStorage.from_url(settings.redis_url)` in entry points. `create_dispatcher(storage)` in `call_bot/app/dispatcher.py`

**Step 3: Update `dependency-injection.md` rule #6**

Add note: Container creation in `call_bot/app/container.py`. Composition root wiring in `main.py` / `main_dev.py`.

**Step 4: Update `testing.md` rule context**

Update any reference to `from main import create_dp` to `from call_bot.app import create_dispatcher`.

**Step 5: Commit**

```
docs: update rules for Phase 29 app extraction
```

---

## Summary

| Task | Files created | Files modified | Files deleted | Tests |
|------|-------------|---------------|--------------|-------|
| 1 | 5 (`app/` core + test) | — | — | 7 |
| 2 | 1 (`prod.py` + test) | 1 (`__init__.py`) | — | 9 |
| 3 | 2 (`dev.py` + test) | — | — | 9 |
| 4 | 1 (`main_dev.py`) | 1 (`main.py` rewrite) | — | — |
| 5 | — | 2 (smoke + scenario) | 1 (`test_main.py`) | existing |
| 6 | — | 4 (config + tests + envs) | — | existing |
| 7 | — | 4 (rules) | — | — |
| **Total** | **9** | **12** | **1** | **25 new** |

**Post-work:** `/lint` -> `/test` -> `/test-quality` -> `/audit` -> `/commit` -> `/progress`
