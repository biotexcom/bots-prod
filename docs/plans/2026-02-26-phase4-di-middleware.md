# Phase 4: DI + Middleware — Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Create Dishka DI providers (InfraProvider, ServiceProvider) and aiogram middleware (TelegramErrorMiddleware, LoggingContextMiddleware) — the wiring layer between infrastructure and business logic.

**Architecture:** Two Dishka providers (APP scope for infra, REQUEST scope for services) wire the existing repository and services. Two custom middleware handle Telegram errors and structlog context binding. Built-in aiogram ChatActionMiddleware is used directly. A `setup_logging()` function configures structlog with `merge_contextvars`.

**Tech Stack:** Dishka 1.8+ (AnyOf, provide, Scope), aiogram 3.25+ (BaseMiddleware, Update), structlog 25+ (contextvars, JSONRenderer, ConsoleRenderer), stamina (retries disabled in tests)

**Design doc:** `docs/plans/2026-02-26-phase4-di-middleware-design.md`

**Rules:** `@.claude/rules/dependency-injection.md`, `@.claude/rules/logging.md`, `@.claude/rules/error-handling.md`, `@.claude/rules/async.md`

---

### Task 1: structlog Configuration

**Files:**
- Create: `call_bot/logging_config.py`
- Test: `tests/test_logging_config.py`

**Step 1: Write the failing tests**

```python
"""Tests for structlog configuration."""

import logging

import structlog

from call_bot.logging_config import setup_logging


class TestSetupLogging:
    def test_json_mode_configures_json_renderer(self) -> None:
        setup_logging(json_logs=True)
        config = structlog.get_config()
        processor_types = [type(p) for p in config["processors"]]
        assert structlog.processors.JSONRenderer in processor_types

    def test_dev_mode_configures_console_renderer(self) -> None:
        setup_logging(json_logs=False)
        config = structlog.get_config()
        processor_types = [type(p) for p in config["processors"]]
        assert structlog.dev.ConsoleRenderer in processor_types

    def test_merge_contextvars_is_first_processor(self) -> None:
        setup_logging(json_logs=False)
        config = structlog.get_config()
        assert config["processors"][0] is structlog.contextvars.merge_contextvars

    def test_noisy_loggers_suppressed(self) -> None:
        setup_logging(json_logs=False)
        assert logging.getLogger("httpx").level == logging.WARNING
        assert logging.getLogger("aiogram.event").level == logging.WARNING
        assert logging.getLogger("hpack").level == logging.WARNING
```

**Step 2: Run tests to verify they fail**

Run: `pytest tests/test_logging_config.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'call_bot.logging_config'`

**Step 3: Write implementation**

```python
"""structlog configuration for call-bot."""

import logging
import sys

import structlog


_NOISY_LOGGERS: tuple[str, ...] = ("httpx", "aiogram.event", "hpack")


def setup_logging(*, json_logs: bool) -> None:
    """Configure structlog and stdlib logging.

    Args:
        json_logs: True for JSON output (production), False for console (dev).
    """
    shared_processors: list[structlog.types.Processor] = [
        structlog.contextvars.merge_contextvars,
        structlog.stdlib.add_log_level,
        structlog.stdlib.add_logger_name,
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.processors.StackInfoRenderer(),
        structlog.processors.ExceptionRenderer(),
    ]

    if json_logs:
        renderer: structlog.types.Processor = structlog.processors.JSONRenderer()
    else:
        renderer = structlog.dev.ConsoleRenderer()

    structlog.configure(
        processors=[*shared_processors, renderer],
        wrapper_class=structlog.make_filtering_bound_logger(logging.INFO),
        context_class=dict,
        logger_factory=structlog.PrintLoggerFactory(file=sys.stderr),
        cache_logger_on_first_use=True,
    )

    for name in _NOISY_LOGGERS:
        logging.getLogger(name).setLevel(logging.WARNING)
```

**Step 4: Run tests to verify they pass**

Run: `pytest tests/test_logging_config.py -v`
Expected: 4 passed

**Step 5: Commit**

```
feat: add structlog configuration (setup_logging)
```

---

### Task 2: InfraProvider (APP scope)

**Files:**
- Create: `call_bot/providers/__init__.py`
- Create: `call_bot/providers/infra_provider.py`
- Test: `tests/providers/__init__.py`
- Test: `tests/providers/test_infra_provider.py`

**Step 1: Write the failing tests**

```python
"""Tests for InfraProvider — APP scope DI provider."""

import pytest

from dishka import make_async_container
from supabase import AsyncClient

from call_bot.config import Settings
from call_bot.providers.infra_provider import InfraProvider


class TestInfraProvider:
    @pytest.mark.asyncio
    async def test_provides_settings(self) -> None:
        container = make_async_container(InfraProvider())
        settings = await container.get(Settings)

        assert isinstance(settings, Settings)
        assert settings.bot_token  # non-empty
        await container.close()

    @pytest.mark.asyncio
    async def test_provides_supabase_client(self) -> None:
        container = make_async_container(InfraProvider())
        client = await container.get(AsyncClient)

        assert isinstance(client, AsyncClient)
        await container.close()

    @pytest.mark.asyncio
    async def test_settings_is_singleton(self) -> None:
        container = make_async_container(InfraProvider())
        s1 = await container.get(Settings)
        s2 = await container.get(Settings)

        assert s1 is s2
        await container.close()
```

**Step 2: Run tests to verify they fail**

Run: `pytest tests/providers/test_infra_provider.py -v`
Expected: FAIL — `ModuleNotFoundError`

**Step 3: Write implementation**

`call_bot/providers/__init__.py` — empty.

```python
"""Infrastructure DI provider — APP scope resources."""

from collections.abc import AsyncIterable

from dishka import Provider, Scope, provide
from supabase import AsyncClient, acreate_client

from call_bot.config import Settings, get_settings


class InfraProvider(Provider):
    """APP scope: Settings and Supabase AsyncClient."""

    @provide(scope=Scope.APP)
    def get_settings(self) -> Settings:
        return get_settings()

    @provide(scope=Scope.APP)
    async def get_supabase(self, settings: Settings) -> AsyncIterable[AsyncClient]:
        client = await acreate_client(settings.supabase_url, settings.supabase_key)
        yield client
        await client.aclose()
```

**Step 4: Run tests to verify they pass**

Run: `pytest tests/providers/test_infra_provider.py -v`
Expected: 3 passed

**Step 5: Commit**

```
feat: add InfraProvider (APP scope — Settings, Supabase client)
```

---

### Task 3: ServiceProvider (REQUEST scope)

**Files:**
- Create: `call_bot/providers/service_provider.py`
- Test: `tests/providers/test_service_provider.py`

**Step 1: Write the failing tests**

```python
"""Tests for ServiceProvider — REQUEST scope DI provider."""

import pytest

from dishka import make_async_container

from call_bot.providers.infra_provider import InfraProvider
from call_bot.providers.service_provider import ServiceProvider
from call_bot.repositories.contact_repo import ContactRepository
from call_bot.services.batch_service import BatchService
from call_bot.services.call_result_service import CallResultService
from call_bot.services.import_service import ImportService
from call_bot.services.protocols import ContactReader, ContactWriter


class TestServiceProvider:
    @pytest.mark.asyncio
    async def test_provides_contact_repository(self) -> None:
        container = make_async_container(InfraProvider(), ServiceProvider())
        async with container() as request:
            repo = await request.get(ContactRepository)
            assert isinstance(repo, ContactRepository)
        await container.close()

    @pytest.mark.asyncio
    async def test_provides_contact_reader_protocol(self) -> None:
        container = make_async_container(InfraProvider(), ServiceProvider())
        async with container() as request:
            reader = await request.get(ContactReader)
            assert isinstance(reader, ContactRepository)
        await container.close()

    @pytest.mark.asyncio
    async def test_provides_contact_writer_protocol(self) -> None:
        container = make_async_container(InfraProvider(), ServiceProvider())
        async with container() as request:
            writer = await request.get(ContactWriter)
            assert isinstance(writer, ContactRepository)
        await container.close()

    @pytest.mark.asyncio
    async def test_provides_batch_service(self) -> None:
        container = make_async_container(InfraProvider(), ServiceProvider())
        async with container() as request:
            service = await request.get(BatchService)
            assert isinstance(service, BatchService)
        await container.close()

    @pytest.mark.asyncio
    async def test_provides_call_result_service(self) -> None:
        container = make_async_container(InfraProvider(), ServiceProvider())
        async with container() as request:
            service = await request.get(CallResultService)
            assert isinstance(service, CallResultService)
        await container.close()

    @pytest.mark.asyncio
    async def test_provides_import_service(self) -> None:
        container = make_async_container(InfraProvider(), ServiceProvider())
        async with container() as request:
            service = await request.get(ImportService)
            assert isinstance(service, ImportService)
        await container.close()
```

**Step 2: Run tests to verify they fail**

Run: `pytest tests/providers/test_service_provider.py -v`
Expected: FAIL — `ModuleNotFoundError`

**Step 3: Write implementation**

```python
"""Service DI provider — REQUEST scope resources."""

from dishka import AnyOf, Provider, Scope, provide

from call_bot.repositories.contact_repo import ContactRepository
from call_bot.services.batch_service import BatchService
from call_bot.services.call_result_service import CallResultService
from call_bot.services.import_service import ImportService
from call_bot.services.protocols import ContactReader, ContactWriter
from supabase import AsyncClient


class ServiceProvider(Provider):
    """REQUEST scope: repository and services."""

    scope = Scope.REQUEST

    @provide
    def get_contact_repo(
        self, client: AsyncClient,
    ) -> AnyOf[ContactRepository, ContactReader, ContactWriter]:
        return ContactRepository(client)

    batch_service = provide(BatchService)
    call_result_service = provide(CallResultService)
    import_service = provide(ImportService)
```

**Step 4: Run tests to verify they pass**

Run: `pytest tests/providers/test_service_provider.py -v`
Expected: 6 passed

**Step 5: Commit**

```
feat: add ServiceProvider (REQUEST scope — repo + services via AnyOf)
```

---

### Task 4: TelegramErrorMiddleware

**Files:**
- Create: `call_bot/middlewares/__init__.py`
- Create: `call_bot/middlewares/error_handler.py`
- Test: `tests/middlewares/__init__.py`
- Test: `tests/middlewares/test_error_handler.py`

**Step 1: Write the failing tests**

```python
"""Tests for TelegramErrorMiddleware."""

from unittest.mock import AsyncMock, patch

import pytest
from aiogram.exceptions import (
    TelegramBadRequest,
    TelegramForbiddenError,
    TelegramRetryAfter,
)

from call_bot.middlewares.error_handler import TelegramErrorMiddleware


@pytest.fixture
def middleware() -> TelegramErrorMiddleware:
    return TelegramErrorMiddleware()


@pytest.fixture
def event() -> AsyncMock:
    return AsyncMock()


@pytest.fixture
def data() -> dict[str, object]:
    return {}


class TestTelegramRetryAfter:
    @pytest.mark.asyncio
    async def test_retries_once_after_sleep(
        self, middleware: TelegramErrorMiddleware, event: AsyncMock, data: dict[str, object],
    ) -> None:
        handler = AsyncMock(side_effect=[TelegramRetryAfter(method=None, message="Flood control exceeded. Retry in 5 seconds"), "ok"])

        with patch("call_bot.middlewares.error_handler.asyncio.sleep") as mock_sleep:
            result = await middleware(handler, event, data)

        mock_sleep.assert_awaited_once()
        assert result == "ok"
        assert handler.await_count == 2

    @pytest.mark.asyncio
    async def test_raises_on_second_retry_after(
        self, middleware: TelegramErrorMiddleware, event: AsyncMock, data: dict[str, object],
    ) -> None:
        exc = TelegramRetryAfter(method=None, message="Flood control exceeded. Retry in 5 seconds")
        handler = AsyncMock(side_effect=exc)

        with patch("call_bot.middlewares.error_handler.asyncio.sleep"):
            with pytest.raises(TelegramRetryAfter):
                await middleware(handler, event, data)


class TestTelegramBadRequest:
    @pytest.mark.asyncio
    async def test_swallows_message_not_modified(
        self, middleware: TelegramErrorMiddleware, event: AsyncMock, data: dict[str, object],
    ) -> None:
        handler = AsyncMock(
            side_effect=TelegramBadRequest(method=None, message="Bad Request: message is not modified"),
        )

        result = await middleware(handler, event, data)

        assert result is None

    @pytest.mark.asyncio
    async def test_raises_other_bad_requests(
        self, middleware: TelegramErrorMiddleware, event: AsyncMock, data: dict[str, object],
    ) -> None:
        handler = AsyncMock(
            side_effect=TelegramBadRequest(method=None, message="Bad Request: chat not found"),
        )

        with pytest.raises(TelegramBadRequest):
            await middleware(handler, event, data)


class TestTelegramForbiddenError:
    @pytest.mark.asyncio
    async def test_swallows_forbidden_error(
        self, middleware: TelegramErrorMiddleware, event: AsyncMock, data: dict[str, object],
    ) -> None:
        handler = AsyncMock(
            side_effect=TelegramForbiddenError(method=None, message="Forbidden: bot was blocked by the user"),
        )

        result = await middleware(handler, event, data)

        assert result is None


class TestNormalFlow:
    @pytest.mark.asyncio
    async def test_passes_through_on_success(
        self, middleware: TelegramErrorMiddleware, event: AsyncMock, data: dict[str, object],
    ) -> None:
        handler = AsyncMock(return_value="ok")

        result = await middleware(handler, event, data)

        assert result == "ok"
        handler.assert_awaited_once_with(event, data)

    @pytest.mark.asyncio
    async def test_propagates_non_telegram_errors(
        self, middleware: TelegramErrorMiddleware, event: AsyncMock, data: dict[str, object],
    ) -> None:
        handler = AsyncMock(side_effect=ValueError("unrelated"))

        with pytest.raises(ValueError, match="unrelated"):
            await middleware(handler, event, data)
```

**Step 2: Run tests to verify they fail**

Run: `pytest tests/middlewares/test_error_handler.py -v`
Expected: FAIL — `ModuleNotFoundError`

**Step 3: Write implementation**

`call_bot/middlewares/__init__.py` — empty.

```python
"""Telegram error handling middleware — global error catch for Telegram API errors."""

import asyncio
from collections.abc import Awaitable, Callable
from typing import Any

import structlog
from aiogram import BaseMiddleware
from aiogram.exceptions import (
    TelegramBadRequest,
    TelegramForbiddenError,
    TelegramRetryAfter,
)
from aiogram.types import TelegramObject

logger = structlog.get_logger(__name__)


class TelegramErrorMiddleware(BaseMiddleware):
    """Global middleware that handles Telegram API errors.

    - TelegramRetryAfter: sleep + 1 retry, then re-raise.
    - TelegramBadRequest "message is not modified": swallow.
    - TelegramForbiddenError: log warning, swallow.
    """

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        try:
            return await handler(event, data)
        except TelegramRetryAfter as e:
            logger.warning(
                "telegram_retry_after",
                retry_after=e.retry_after,
            )
            await asyncio.sleep(e.retry_after)
            try:
                return await handler(event, data)
            except TelegramRetryAfter:
                logger.error("telegram_retry_after_twice", retry_after=e.retry_after)
                raise
        except TelegramBadRequest as e:
            if "message is not modified" in str(e):
                logger.debug("telegram_message_not_modified")
                return None
            raise
        except TelegramForbiddenError:
            logger.warning("telegram_user_blocked_bot")
            return None
```

**Step 4: Run tests to verify they pass**

Run: `pytest tests/middlewares/test_error_handler.py -v`
Expected: 7 passed

**Step 5: Commit**

```
feat: add TelegramErrorMiddleware (retry, not-modified, forbidden)
```

---

### Task 5: LoggingContextMiddleware

**Files:**
- Create: `call_bot/middlewares/logging_context.py`
- Test: `tests/middlewares/test_logging_context.py`

**Step 1: Write the failing tests**

```python
"""Tests for LoggingContextMiddleware."""

from unittest.mock import AsyncMock, patch

import pytest
import structlog

from call_bot.middlewares.logging_context import LoggingContextMiddleware


@pytest.fixture
def middleware() -> LoggingContextMiddleware:
    return LoggingContextMiddleware()


@pytest.fixture(autouse=True)
def _clear_structlog_context() -> None:
    """Ensure clean structlog context for each test."""
    structlog.contextvars.clear_contextvars()


class TestLoggingContextMiddleware:
    @pytest.mark.asyncio
    async def test_binds_user_id(self, middleware: LoggingContextMiddleware) -> None:
        user = AsyncMock()
        user.id = 12345
        event = AsyncMock()
        event.event_type = "message"
        data: dict[str, object] = {"event_from_user": user}
        handler = AsyncMock(return_value=None)

        await middleware(handler, event, data)

        # Verify handler was called
        handler.assert_awaited_once_with(event, data)

    @pytest.mark.asyncio
    async def test_binds_context_during_handler(
        self, middleware: LoggingContextMiddleware,
    ) -> None:
        """Verify that user_id and update_type are bound while handler runs."""
        captured: dict[str, object] = {}

        async def capturing_handler(event: object, data: dict[str, object]) -> None:
            ctx = structlog.contextvars.get_contextvars()
            captured.update(ctx)

        user = AsyncMock()
        user.id = 42
        event = AsyncMock()
        event.event_type = "callback_query"
        data: dict[str, object] = {"event_from_user": user}

        await middleware(capturing_handler, event, data)

        assert captured["user_id"] == 42
        assert captured["update_type"] == "callback_query"

    @pytest.mark.asyncio
    async def test_clears_context_after_handler(
        self, middleware: LoggingContextMiddleware,
    ) -> None:
        user = AsyncMock()
        user.id = 42
        event = AsyncMock()
        event.event_type = "message"
        data: dict[str, object] = {"event_from_user": user}
        handler = AsyncMock(return_value=None)

        await middleware(handler, event, data)

        ctx = structlog.contextvars.get_contextvars()
        assert "user_id" not in ctx
        assert "update_type" not in ctx

    @pytest.mark.asyncio
    async def test_clears_context_on_error(
        self, middleware: LoggingContextMiddleware,
    ) -> None:
        user = AsyncMock()
        user.id = 42
        event = AsyncMock()
        event.event_type = "message"
        data: dict[str, object] = {"event_from_user": user}
        handler = AsyncMock(side_effect=ValueError("boom"))

        with pytest.raises(ValueError):
            await middleware(handler, event, data)

        ctx = structlog.contextvars.get_contextvars()
        assert "user_id" not in ctx

    @pytest.mark.asyncio
    async def test_handles_missing_user(
        self, middleware: LoggingContextMiddleware,
    ) -> None:
        """When event_from_user is None (channel post, etc.)."""
        captured: dict[str, object] = {}

        async def capturing_handler(event: object, data: dict[str, object]) -> None:
            ctx = structlog.contextvars.get_contextvars()
            captured.update(ctx)

        event = AsyncMock()
        event.event_type = "channel_post"
        data: dict[str, object] = {}  # no event_from_user

        await middleware(capturing_handler, event, data)

        assert captured.get("user_id") is None
        assert captured["update_type"] == "channel_post"
```

**Step 2: Run tests to verify they fail**

Run: `pytest tests/middlewares/test_logging_context.py -v`
Expected: FAIL — `ModuleNotFoundError`

**Step 3: Write implementation**

```python
"""Logging context middleware — binds user_id and update_type to structlog."""

from collections.abc import Awaitable, Callable
from typing import Any

import structlog
from aiogram import BaseMiddleware
from aiogram.types import TelegramObject, Update

logger = structlog.get_logger(__name__)


class LoggingContextMiddleware(BaseMiddleware):
    """Bind user_id and update_type to structlog contextvars on every update."""

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        structlog.contextvars.clear_contextvars()

        user = data.get("event_from_user")
        user_id = user.id if user else None
        update_type: str = "unknown"
        if isinstance(event, Update):
            update_type = event.event_type

        structlog.contextvars.bind_contextvars(
            user_id=user_id,
            update_type=update_type,
        )
        try:
            return await handler(event, data)
        finally:
            structlog.contextvars.clear_contextvars()
```

**Step 4: Run tests to verify they pass**

Run: `pytest tests/middlewares/test_logging_context.py -v`
Expected: 5 passed

**Step 5: Commit**

```
feat: add LoggingContextMiddleware (user_id + update_type)
```

---

### Task 6: Post-work command sequence

Run the mandatory post-work commands:

**Step 1:** `/lint` — ruff + mypy + PyCharm diagnostics, fix all issues

**Step 2:** `/test` — run all tests, fix failures

**Step 3:** `/test-quality` — hypothesis + mutmut, verify test quality

**Step 4:** `/audit` — complexity, dead code, security, typing, error handling

**Step 5:** `/commit` — commit the result

**Step 6:** `/progress` — update PROGRESS.md
