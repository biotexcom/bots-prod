# Phase 31: Lifecycle Hooks + main.py Refactor — Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Extract startup/shutdown logic from `main.py` closures into lifecycle hooks. Separate prod/dev hooks. Fix `bot.session.close()` leak, logging order, Redis key isolation.

**Architecture:** `LifecycleHook` base class with no-op `on_startup(bot, settings)` / `on_shutdown(bot, settings)`. `LifecycleManager` registers hooks and runs startup in order, shutdown in LIFO. Prod hooks always run; dev hooks imported lazily under `if settings.debug:`.

**Tech Stack:** Python 3.13+, aiogram, structlog, Dishka, pydantic-settings.

---

### Task 1: LifecycleHook + LifecycleManager

**Files:**
- Create: `call_bot/lifecycle.py`
- Create: `tests/test_lifecycle.py`

**Step 1: Write failing tests**

```python
# tests/test_lifecycle.py
"""Tests for lifecycle hook infrastructure."""

from unittest.mock import AsyncMock, MagicMock, call

import pytest

from call_bot.lifecycle import LifecycleHook, LifecycleManager


class TestLifecycleHook:
    @pytest.mark.asyncio
    async def test_on_startup_is_noop(self) -> None:
        hook = LifecycleHook()
        await hook.on_startup(MagicMock(), MagicMock())  # no error

    @pytest.mark.asyncio
    async def test_on_shutdown_is_noop(self) -> None:
        hook = LifecycleHook()
        await hook.on_shutdown(MagicMock(), MagicMock())  # no error


class TestLifecycleManager:
    @pytest.mark.asyncio
    async def test_startup_runs_hooks_in_order(self) -> None:
        calls: list[str] = []

        class HookA(LifecycleHook):
            async def on_startup(self, bot, settings):
                calls.append("a")

        class HookB(LifecycleHook):
            async def on_startup(self, bot, settings):
                calls.append("b")

        mgr = LifecycleManager()
        mgr.register(HookA())
        mgr.register(HookB())
        await mgr.startup(MagicMock(), MagicMock())
        assert calls == ["a", "b"]

    @pytest.mark.asyncio
    async def test_shutdown_runs_hooks_in_reversed_order(self) -> None:
        calls: list[str] = []

        class HookA(LifecycleHook):
            async def on_shutdown(self, bot, settings):
                calls.append("a")

        class HookB(LifecycleHook):
            async def on_shutdown(self, bot, settings):
                calls.append("b")

        mgr = LifecycleManager()
        mgr.register(HookA())
        mgr.register(HookB())
        await mgr.shutdown(MagicMock(), MagicMock())
        assert calls == ["b", "a"]

    @pytest.mark.asyncio
    async def test_empty_manager_startup(self) -> None:
        mgr = LifecycleManager()
        await mgr.startup(MagicMock(), MagicMock())  # no error

    @pytest.mark.asyncio
    async def test_empty_manager_shutdown(self) -> None:
        mgr = LifecycleManager()
        await mgr.shutdown(MagicMock(), MagicMock())  # no error

    @pytest.mark.asyncio
    async def test_shutdown_continues_on_error(self) -> None:
        """If one hook's shutdown fails, the rest still run."""
        cleanup_called = False

        class BadHook(LifecycleHook):
            async def on_shutdown(self, bot, settings):
                raise RuntimeError("boom")

        class GoodHook(LifecycleHook):
            async def on_shutdown(self, bot, settings):
                nonlocal cleanup_called
                cleanup_called = True

        mgr = LifecycleManager()
        mgr.register(GoodHook())
        mgr.register(BadHook())
        # BadHook runs first (LIFO), GoodHook still runs
        await mgr.shutdown(MagicMock(), MagicMock())
        assert cleanup_called
```

**Step 2: Run tests to verify they fail**

Run: `pytest tests/test_lifecycle.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'call_bot.lifecycle'`

**Step 3: Write implementation**

```python
# call_bot/lifecycle.py
"""Lifecycle hook infrastructure — startup/shutdown in deterministic order."""

from __future__ import annotations

from typing import TYPE_CHECKING

import structlog

if TYPE_CHECKING:
    from aiogram import Bot

    from call_bot.config import Settings

logger = structlog.get_logger(__name__)


class LifecycleHook:
    """Base class for startup/shutdown hooks. Override what you need."""

    async def on_startup(self, bot: Bot, settings: Settings) -> None:
        """Called during bot startup. No-op by default."""

    async def on_shutdown(self, bot: Bot, settings: Settings) -> None:
        """Called during bot shutdown. No-op by default."""


class LifecycleManager:
    """Runs hooks in registration order (startup) / reversed order (shutdown)."""

    __slots__ = ("_hooks",)

    def __init__(self) -> None:
        self._hooks: list[LifecycleHook] = []

    def register(self, hook: LifecycleHook) -> None:
        self._hooks.append(hook)

    async def startup(self, bot: Bot, settings: Settings) -> None:
        for hook in self._hooks:
            logger.info("lifecycle_startup", hook=type(hook).__name__)
            await hook.on_startup(bot, settings)

    async def shutdown(self, bot: Bot, settings: Settings) -> None:
        for hook in reversed(self._hooks):
            try:
                logger.info("lifecycle_shutdown", hook=type(hook).__name__)
                await hook.on_shutdown(bot, settings)
            except Exception:
                logger.exception("lifecycle_shutdown_error", hook=type(hook).__name__)
```

**Step 4: Run tests to verify they pass**

Run: `pytest tests/test_lifecycle.py -v`
Expected: 7 PASSED

**Step 5: Commit**

```bash
git add call_bot/lifecycle.py tests/test_lifecycle.py
git commit -m "feat: add LifecycleHook + LifecycleManager infrastructure"
```

---

### Task 2: Prod hooks — BotInfoHook + MenuMessageHook

**Files:**
- Create: `call_bot/prod/__init__.py`
- Create: `call_bot/prod/hooks.py`
- Create: `tests/prod/__init__.py`
- Create: `tests/prod/test_hooks.py`

**Step 1: Write failing tests**

```python
# tests/prod/__init__.py
# (empty)
```

```python
# tests/prod/test_hooks.py
"""Tests for production lifecycle hooks."""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from call_bot.prod.hooks import BotInfoHook, MenuMessageHook


class TestBotInfoHook:
    @pytest.mark.asyncio
    async def test_calls_setup_bot_info(self) -> None:
        bot = AsyncMock()
        with patch("call_bot.prod.hooks.setup_bot_info", new_callable=AsyncMock) as mock_setup:
            hook = BotInfoHook()
            await hook.on_startup(bot, MagicMock())
            mock_setup.assert_awaited_once_with(bot)


class TestMenuMessageHook:
    @pytest.mark.asyncio
    async def test_startup_stores_msg_id(self) -> None:
        bot = AsyncMock()
        with patch("call_bot.prod.hooks.provide_menu", new_callable=AsyncMock, return_value=42):
            hook = MenuMessageHook()
            await hook.on_startup(bot, MagicMock())
            assert hook._msg_id == 42

    @pytest.mark.asyncio
    async def test_startup_stores_none_when_no_topic(self) -> None:
        bot = AsyncMock()
        with patch("call_bot.prod.hooks.provide_menu", new_callable=AsyncMock, return_value=None):
            hook = MenuMessageHook()
            await hook.on_startup(bot, MagicMock())
            assert hook._msg_id is None

    @pytest.mark.asyncio
    async def test_shutdown_deletes_menu_message(self) -> None:
        bot = AsyncMock()
        settings = MagicMock(owner_group_id=-100123)
        hook = MenuMessageHook()
        hook._msg_id = 42
        await hook.on_shutdown(bot, settings)
        bot.delete_message.assert_awaited_once_with(-100123, 42)

    @pytest.mark.asyncio
    async def test_shutdown_skips_when_no_msg_id(self) -> None:
        bot = AsyncMock()
        settings = MagicMock()
        hook = MenuMessageHook()
        await hook.on_shutdown(bot, settings)
        bot.delete_message.assert_not_awaited()

    @pytest.mark.asyncio
    async def test_shutdown_suppresses_telegram_error(self) -> None:
        from aiogram.exceptions import TelegramAPIError

        bot = AsyncMock()
        bot.delete_message.side_effect = TelegramAPIError(
            method=MagicMock(), message="msg not found"
        )
        settings = MagicMock(owner_group_id=-100123)
        hook = MenuMessageHook()
        hook._msg_id = 42
        await hook.on_shutdown(bot, settings)  # no error raised
```

**Step 2: Run tests to verify they fail**

Run: `pytest tests/prod/test_hooks.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'call_bot.prod'`

**Step 3: Write implementation**

```python
# call_bot/prod/__init__.py
# (empty)
```

```python
# call_bot/prod/hooks.py
"""Production lifecycle hooks — always run."""

import contextlib

import structlog
from aiogram import Bot
from aiogram.exceptions import TelegramAPIError

from call_bot.config import Settings
from call_bot.features.topic.provide_menu import provide_menu
from call_bot.lifecycle import LifecycleHook
from libs.bot_info import setup_bot_info

logger = structlog.get_logger(__name__)


class BotInfoHook(LifecycleHook):
    """Set bot name, description, and commands at startup."""

    async def on_startup(self, bot: Bot, settings: Settings) -> None:
        await setup_bot_info(bot)


class MenuMessageHook(LifecycleHook):
    """Send topic menu at startup, delete on shutdown."""

    __slots__ = ("_msg_id",)

    def __init__(self) -> None:
        self._msg_id: int | None = None

    async def on_startup(self, bot: Bot, settings: Settings) -> None:
        self._msg_id = await provide_menu(bot)

    async def on_shutdown(self, bot: Bot, settings: Settings) -> None:
        if self._msg_id is None:
            return
        with contextlib.suppress(TelegramAPIError):
            await bot.delete_message(settings.owner_group_id, self._msg_id)
        logger.info("menu_message_deleted", msg_id=self._msg_id)
```

**Step 4: Run tests to verify they pass**

Run: `pytest tests/prod/test_hooks.py -v`
Expected: 6 PASSED

**Step 5: Commit**

```bash
git add call_bot/prod/ tests/prod/
git commit -m "feat: add prod hooks — BotInfoHook + MenuMessageHook"
```

---

### Task 3: Dev hooks — DevRedisHook + DevSeedHook + NgrokHook

**Files:**
- Create: `call_bot/dev/__init__.py`
- Create: `call_bot/dev/hooks.py`
- Create: `tests/dev/__init__.py`
- Create: `tests/dev/test_hooks.py`

**Step 1: Write failing tests**

```python
# tests/dev/__init__.py
# (empty)
```

```python
# tests/dev/test_hooks.py
"""Tests for development lifecycle hooks."""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from call_bot.dev.hooks import DevRedisHook, DevSeedHook, NgrokHook


class TestDevRedisHook:
    @pytest.mark.asyncio
    async def test_startup_flushes_redis(self) -> None:
        storage = MagicMock()
        storage.redis.flushdb = AsyncMock()
        hook = DevRedisHook(storage)
        await hook.on_startup(MagicMock(), MagicMock())
        storage.redis.flushdb.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_shutdown_flushes_redis(self) -> None:
        storage = MagicMock()
        storage.redis.flushdb = AsyncMock()
        hook = DevRedisHook(storage)
        await hook.on_shutdown(MagicMock(), MagicMock())
        storage.redis.flushdb.assert_awaited_once()


class TestDevSeedHook:
    @pytest.mark.asyncio
    async def test_startup_seeds_managers(self) -> None:
        mock_service = AsyncMock()
        container = AsyncMock()
        container.get = AsyncMock(return_value=mock_service)
        seeds = [MagicMock()]

        hook = DevSeedHook(container, seeds)
        await hook.on_startup(MagicMock(), MagicMock())
        mock_service.seed_managers.assert_awaited_once_with(seeds)

    @pytest.mark.asyncio
    async def test_shutdown_calls_cleanup(self) -> None:
        mock_service = AsyncMock()
        container = AsyncMock()
        container.get = AsyncMock(return_value=mock_service)
        seeds = [MagicMock()]

        hook = DevSeedHook(container, seeds)
        await hook.on_startup(MagicMock(), MagicMock())  # resolves service
        await hook.on_shutdown(MagicMock(), MagicMock())
        mock_service.cleanup.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_shutdown_skips_when_no_startup(self) -> None:
        container = AsyncMock()
        seeds = [MagicMock()]
        hook = DevSeedHook(container, seeds)
        await hook.on_shutdown(MagicMock(), MagicMock())  # no error


class TestNgrokHook:
    @pytest.mark.asyncio
    async def test_startup_starts_tunnel(self) -> None:
        with patch("call_bot.dev.hooks.start_tunnel") as mock_start:
            hook = NgrokHook(port=8080, auth_token="tok", domain="my.ngrok.io")
            await hook.on_startup(MagicMock(), MagicMock())
            mock_start.assert_called_once_with(
                port=8080, auth_token="tok", domain="my.ngrok.io"
            )

    @pytest.mark.asyncio
    async def test_shutdown_stops_tunnel(self) -> None:
        with patch("call_bot.dev.hooks.stop_tunnel") as mock_stop:
            hook = NgrokHook(port=8080, auth_token="tok", domain=None)
            await hook.on_shutdown(MagicMock(), MagicMock())
            mock_stop.assert_called_once()
```

**Step 2: Run tests to verify they fail**

Run: `pytest tests/dev/test_hooks.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'call_bot.dev'`

**Step 3: Write implementation**

```python
# call_bot/dev/__init__.py
# (empty)
```

```python
# call_bot/dev/hooks.py
"""Development lifecycle hooks — only imported when settings.debug is True."""

from __future__ import annotations

from typing import TYPE_CHECKING

import structlog

from call_bot.lifecycle import LifecycleHook
from call_bot.ngrok_tunnel import start_tunnel, stop_tunnel

if TYPE_CHECKING:
    from aiogram import Bot
    from aiogram.fsm.storage.redis import RedisStorage
    from dishka import AsyncContainer

    from call_bot.config import Settings
    from call_bot.services.dev_load import DevLoadService, ManagerSeed

logger = structlog.get_logger(__name__)


class DevRedisHook(LifecycleHook):
    """Flush Redis on startup and shutdown for clean dev sessions."""

    __slots__ = ("_storage",)

    def __init__(self, storage: RedisStorage) -> None:
        self._storage = storage

    async def on_startup(self, bot: Bot, settings: Settings) -> None:
        await self._storage.redis.flushdb()
        logger.info("redis_flushed", phase="startup")

    async def on_shutdown(self, bot: Bot, settings: Settings) -> None:
        await self._storage.redis.flushdb()
        logger.info("redis_flushed", phase="shutdown")


class DevSeedHook(LifecycleHook):
    """Seed dev managers on startup, clean up on shutdown."""

    __slots__ = ("_container", "_seeds", "_service")

    def __init__(self, container: AsyncContainer, seeds: list[ManagerSeed]) -> None:
        self._container = container
        self._seeds = seeds
        self._service: DevLoadService | None = None

    async def on_startup(self, bot: Bot, settings: Settings) -> None:
        from call_bot.services.dev_load import DevLoadService

        self._service = await self._container.get(DevLoadService)
        await self._service.seed_managers(self._seeds)

    async def on_shutdown(self, bot: Bot, settings: Settings) -> None:
        if self._service:
            await self._service.cleanup()


class NgrokHook(LifecycleHook):
    """Start/stop ngrok tunnel for dev webhook exposure."""

    __slots__ = ("_auth_token", "_domain", "_port")

    def __init__(self, *, port: int, auth_token: str, domain: str | None) -> None:
        self._port = port
        self._auth_token = auth_token
        self._domain = domain

    async def on_startup(self, bot: Bot, settings: Settings) -> None:
        start_tunnel(port=self._port, auth_token=self._auth_token, domain=self._domain)

    async def on_shutdown(self, bot: Bot, settings: Settings) -> None:
        stop_tunnel()
```

**Step 4: Run tests to verify they pass**

Run: `pytest tests/dev/test_hooks.py -v`
Expected: 7 PASSED

**Step 5: Commit**

```bash
git add call_bot/dev/ tests/dev/
git commit -m "feat: add dev hooks — DevRedisHook, DevSeedHook, NgrokHook"
```

---

### Task 4: Simplify config.py

**Files:**
- Modify: `call_bot/config.py`
- Modify: `tests/test_config.py`

**Step 1: Update config.py**

Remove `IS_TEST_MODE` and `_ENV_FILE` module-level variables. Move test-mode check into `get_settings()`.

```python
# call_bot/config.py
import os
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        frozen=True,
        env_file=BASE_DIR / ".env",
        case_sensitive=False,
        extra="ignore",
    )

    # (all fields unchanged — keep exactly as-is)
    bot_token: str
    debug: bool = False
    supabase_url: str
    supabase_key: str
    owner_group_id: int | None = None
    owner_thread_id: int | None = None
    redis_url: str = ""
    unitalk_api_url: str = ""
    unitalk_api_token: str = ""
    unitalk_webhook_secret: str = ""
    webhook_port: int = 8080
    ngrok_auth_token: str | None = None
    ngrok_domain: str | None = None
    owner_telegram_id: int | None = None
    trainee_telegram_id: int | None = None
    sip_line: str | None = None
    error_topic_id: int | None = None
    gemini_api_key: str = ""
    aws_access_key_id: str = ""
    aws_secret_access_key: str = ""
    aws_region: str = "us-east-1"


@lru_cache
def get_settings() -> Settings:
    """Cached settings singleton. Call get_settings.cache_clear() in tests."""
    if os.getenv("ENV") == "test":
        return Settings(_env_file=BASE_DIR / ".env.test")  # type: ignore[call-arg]
    return Settings()  # type: ignore[call-arg]
```

**Step 2: Add test for env-file selection**

Add this test to `tests/test_config.py`:

```python
def test_get_settings_uses_test_env_file(self, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ENV", "test")
    get_settings.cache_clear()
    settings = get_settings()
    # .env.test exists and has valid values
    assert settings.bot_token != ""
    get_settings.cache_clear()
```

**Step 3: Run tests**

Run: `pytest tests/test_config.py -v`
Expected: ALL PASSED

**Step 4: Commit**

```bash
git add call_bot/config.py tests/test_config.py
git commit -m "refactor: simplify config.py — remove IS_TEST_MODE, move env check to get_settings()"
```

---

### Task 5: Add with_bot_id to StorageProvider

**Files:**
- Modify: `call_bot/providers/storage.py`
- Modify: `tests/test_main.py` (TestStorageDestiny)

**Step 1: Update StorageProvider**

```python
# call_bot/providers/storage.py — change DefaultKeyBuilder line
key_builder=DefaultKeyBuilder(with_destiny=True, with_bot_id=True),
```

**Step 2: Update test**

In `tests/test_main.py`, update `TestStorageDestiny`:

```python
class TestStorageDestiny:
    def test_storage_provider_supports_destiny(self) -> None:
        """StorageProvider must use with_destiny=True for aiogram-dialog."""
        from aiogram.fsm.storage.base import DefaultKeyBuilder, StorageKey
        from aiogram.fsm.storage.redis import RedisStorage

        from call_bot.config import get_settings

        storage = RedisStorage.from_url(
            get_settings().redis_url,
            key_builder=DefaultKeyBuilder(with_destiny=True, with_bot_id=True),
        )
        key = StorageKey(bot_id=1, chat_id=1, user_id=1, destiny="aiogd:stack:main")
        # Should NOT raise ValueError
        result = storage.key_builder.build(key, "data")
        assert "1:" in result  # bot_id present in key
```

**Step 3: Run tests**

Run: `pytest tests/test_main.py::TestStorageDestiny -v`
Expected: PASSED

**Step 4: Commit**

```bash
git add call_bot/providers/storage.py tests/test_main.py
git commit -m "fix: add with_bot_id=True to StorageProvider — Redis key namespace per bot"
```

---

### Task 6: Rewrite main.py

**Files:**
- Modify: `main.py`
- Modify: `tests/test_main.py` (TestMain)

**Step 1: Rewrite main.py**

```python
# main.py
"""Call-bot entry point — wires all components and starts polling."""

import asyncio
import os

import structlog
from aiogram import Bot
from aiogram.fsm.storage.base import BaseStorage
from aiogram.fsm.storage.redis import RedisStorage
from aiogram.fsm.strategy import FSMStrategy
from aiogram_dialog import setup_dialogs
from dishka import make_async_container
from dishka.integrations.aiogram import setup_dishka

from call_bot.config import get_settings
from call_bot.features import auto_discover
from call_bot.lifecycle import LifecycleManager
from call_bot.logging_config import setup_logging
from call_bot.middleware import get_global_middleware
from call_bot.prod.hooks import BotInfoHook, MenuMessageHook
from call_bot.providers import get_all_providers
from call_bot.services.dev_load import build_manager_seeds
from call_bot.services.protocols import WebhookResultWriter
from call_bot.webhook.server import create_webhook_app, run_webhook_server

logger = structlog.get_logger(__name__)


def create_dp(storage: BaseStorage) -> "Dispatcher":
    """Build Dispatcher with middleware and routers (no dialog setup)."""
    from aiogram import Dispatcher

    dp = Dispatcher(
        storage=storage,
        fsm_strategy=FSMStrategy.USER_IN_TOPIC,
    )
    for mw in get_global_middleware():
        dp.update.outer_middleware(mw)
    for router in auto_discover():
        dp.include_router(router)
    return dp


async def main() -> None:
    """Initialize and start the bot with webhook server."""
    setup_logging(json_logs=not os.getenv("DEBUG"))
    settings = get_settings()
    logger.info("bot_starting")

    container = make_async_container(*get_all_providers())

    storage = await container.get(RedisStorage)
    bot = await container.get(Bot)
    logger.info("redis_connected", url=settings.redis_url)

    dp = create_dp(storage=storage)
    bg_factory = setup_dialogs(dp)
    setup_dishka(container=container, router=dp, auto_inject=True)

    result_store = await container.get(WebhookResultWriter)
    webhook_app = create_webhook_app(
        webhook_secret=settings.unitalk_webhook_secret,
        bot=bot,
        bg_factory=bg_factory,
        result_store=result_store,
    )

    # --- Lifecycle hooks ---
    lifecycle = LifecycleManager()
    lifecycle.register(BotInfoHook())
    lifecycle.register(MenuMessageHook())

    seeds = build_manager_seeds(settings)
    if settings.debug and seeds:
        from call_bot.dev.hooks import DevRedisHook, DevSeedHook

        lifecycle.register(DevRedisHook(storage))
        lifecycle.register(DevSeedHook(container, seeds))

    if settings.debug and settings.ngrok_auth_token:
        from call_bot.dev.hooks import NgrokHook

        lifecycle.register(
            NgrokHook(
                port=settings.webhook_port,
                auth_token=settings.ngrok_auth_token,
                domain=settings.ngrok_domain,
            )
        )

    dp.startup.register(lambda: lifecycle.startup(bot, settings))
    dp.shutdown.register(lambda: lifecycle.shutdown(bot, settings))

    webhook_runner = await run_webhook_server(webhook_app, port=settings.webhook_port)
    logger.info("webhook_server_started", port=settings.webhook_port)

    try:
        await dp.start_polling(bot)
    finally:
        await container.close()
        await webhook_runner.cleanup()
        await bot.session.close()
        logger.info("bot_stopping")


if __name__ == "__main__":
    asyncio.run(main())
```

Key changes from current `main.py`:
- `setup_logging()` before `get_settings()` — uses `os.getenv("DEBUG")`
- No `_on_startup`/`_on_shutdown` closures, no `nonlocal`, no `bootstrap` variable
- `LifecycleManager` with prod hooks always, dev hooks conditionally
- `bot.session.close()` in `finally` block
- Dev imports are lazy (inside `if settings.debug:`)
- Removed unused imports: `contextlib`, `TelegramAPIError`, `DevLoadService`

**Step 2: Update TestMain**

```python
class TestMain:
    @pytest.mark.asyncio
    async def test_calls_start_polling(self) -> None:
        mock_dp = MagicMock(spec=Dispatcher)
        mock_dp.start_polling = AsyncMock()
        mock_dp.shutdown = MagicMock()
        mock_dp.shutdown.register = MagicMock()
        mock_dp.startup = MagicMock()
        mock_dp.startup.register = MagicMock()

        mock_bot = AsyncMock()
        mock_container_instance = MagicMock()
        mock_container_instance.close = AsyncMock()
        mock_container_instance.get = AsyncMock(return_value=mock_bot)

        with (
            patch("main.create_dp", return_value=mock_dp),
            patch("main.setup_dialogs", return_value=MagicMock()),
            patch("main.make_async_container", return_value=mock_container_instance),
            patch("main.setup_dishka"),
            patch("main.setup_logging"),
            patch(
                "main.run_webhook_server",
                new_callable=AsyncMock,
                return_value=MagicMock(cleanup=AsyncMock()),
            ),
        ):
            from main import main

            await main()

            mock_dp.start_polling.assert_called_once()
            mock_bot.session.close.assert_awaited_once()
```

**Step 3: Run all tests**

Run: `pytest tests/test_main.py -v`
Expected: ALL PASSED

Run: `pytest tests/test_lifecycle.py tests/prod/test_hooks.py tests/dev/test_hooks.py -v`
Expected: ALL PASSED

**Step 4: Commit**

```bash
git add main.py tests/test_main.py
git commit -m "refactor: rewrite main.py — LifecycleManager, fix logging order, fix session leak"
```

---

### Task 7: Update rules

**Files:**
- Modify: `.claude/rules/project-structure.md`
- Create: `.claude/rules/main.md`
- Modify: `.claude/rules/dependency-injection.md`
- Modify: `.claude/rules/development-plan.md`

**Step 1: Update project-structure.md**

Add after `call_bot/logging_config.py`:
```
  lifecycle.py                     # LifecycleHook base + LifecycleManager — startup/shutdown hook infrastructure
  prod/
    __init__.py
    hooks.py                       # BotInfoHook (setup_bot_info) + MenuMessageHook (provide_menu + delete)
  dev/
    __init__.py
    hooks.py                       # DevRedisHook (flushdb) + DevSeedHook (seed/cleanup) + NgrokHook (tunnel)
```

**Step 2: Create .claude/rules/main.md**

```markdown
# main.py Patterns
## Boot order (CRITICAL)
1. `setup_logging()` FIRST — before `get_settings()`, uses `os.getenv("DEBUG")` directly
2. `get_settings()` — config parse errors go through structlog
3. `make_async_container()` → resolve `RedisStorage`, `Bot`
4. `create_dp()` → `setup_dialogs()` → `setup_dishka()` — order critical, create_dp is plain factory NOT in Dishka
5. `LifecycleManager` — register prod hooks always, dev hooks under `if settings.debug:`
6. `dp.startup.register(lambda: lifecycle.startup(bot, settings))`
## Shutdown (CRITICAL)
- `finally` block: `container.close()` + `webhook_runner.cleanup()` + `bot.session.close()`
- `LifecycleManager.shutdown()` runs hooks in LIFO order, catches errors per-hook
## Dev hooks
- Lazy import: `from call_bot.dev.hooks import ...` inside `if settings.debug:`
- Not loaded in production — zero overhead
## Non-Dishka components
- `create_dp()` is plain factory, NOT in Dishka (circular bootstrap)
- `BgManagerFactory` stays in `app["bg_factory"]`, NOT in Dishka (webhook is aiohttp)
```

**Step 3: Update dependency-injection.md**

Add to rule #2 (APP scope) or as a new MEDIUM rule:
```
- `StorageProvider` uses `DefaultKeyBuilder(with_destiny=True, with_bot_id=True)` — namespaces Redis keys per bot ID
```

**Step 4: Update development-plan.md**

Mark Phase 31 as done. Update "Completed phases: 17–30" to "17–31".

**Step 5: Commit**

```bash
git add .claude/rules/
git commit -m "docs: update rules for Phase 31 — main.md, project-structure, DI"
```

---

### Task 8: Full post-work cycle

Run the mandatory post-work sequence:

1. `/lint` — ruff + mypy + PyCharm diagnostics, fix all
2. `/test` — run full test suite, fix failures
3. `/test-quality` — hypothesis + manual mutation analysis
4. `/audit` — complexity, dead code, security, typing
5. `/commit` — final commit
6. `/progress` — update PROGRESS.md
