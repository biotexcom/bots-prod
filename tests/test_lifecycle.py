"""Tests for lifecycle hook infrastructure."""

from typing import Any
from unittest.mock import MagicMock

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
            async def on_startup(self, bot: Any, settings: Any) -> None:
                calls.append("a")

        class HookB(LifecycleHook):
            async def on_startup(self, bot: Any, settings: Any) -> None:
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
            async def on_shutdown(self, bot: Any, settings: Any) -> None:
                calls.append("a")

        class HookB(LifecycleHook):
            async def on_shutdown(self, bot: Any, settings: Any) -> None:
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
            async def on_shutdown(self, bot: Any, settings: Any) -> None:
                raise RuntimeError("boom")

        class GoodHook(LifecycleHook):
            async def on_shutdown(self, bot: Any, settings: Any) -> None:
                nonlocal cleanup_called
                cleanup_called = True

        mgr = LifecycleManager()
        mgr.register(GoodHook())
        mgr.register(BadHook())
        # BadHook runs first (LIFO), GoodHook still runs
        await mgr.shutdown(MagicMock(), MagicMock())
        assert cleanup_called
