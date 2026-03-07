"""Tests for development lifecycle hooks."""

from typing import Any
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
        seeds: list[Any] = [MagicMock()]

        hook = DevSeedHook(container, seeds)
        await hook.on_startup(MagicMock(), MagicMock())
        mock_service.seed_managers.assert_awaited_once_with(seeds)

    @pytest.mark.asyncio
    async def test_shutdown_calls_cleanup(self) -> None:
        mock_service = AsyncMock()
        container = AsyncMock()
        container.get = AsyncMock(return_value=mock_service)
        seeds: list[Any] = [MagicMock()]

        hook = DevSeedHook(container, seeds)
        await hook.on_startup(MagicMock(), MagicMock())  # resolves service
        await hook.on_shutdown(MagicMock(), MagicMock())
        mock_service.cleanup.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_shutdown_skips_when_no_startup(self) -> None:
        container = AsyncMock()
        seeds: list[Any] = [MagicMock()]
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
