"""Tests for feature auto-discovery via auto_discover()."""

from aiogram import Router

from apps.call_bot.features import auto_discover
from apps.call_bot.features.trainee import setup as setup_manager


class TestAutoDiscover:
    async def test_returns_list(self) -> None:
        routers = await auto_discover()
        assert isinstance(routers, list)

    async def test_all_items_are_routers(self) -> None:
        routers = await auto_discover()
        for r in routers:
            assert isinstance(r, Router)

    async def test_finds_all_features(self) -> None:
        routers = await auto_discover()
        names = [r.name for r in routers]
        assert "call_trainee" in names

    async def test_exactly_one_router(self) -> None:
        routers = await auto_discover()
        assert len(routers) == 1

    async def test_returns_fresh_instances(self) -> None:
        """Each call to auto_discover creates new router instances."""
        first = await auto_discover()
        second = await auto_discover()
        for r1, r2 in zip(first, second, strict=True):
            assert r1 is not r2


class TestManagerSetup:
    def test_returns_router(self) -> None:
        router = setup_manager()
        assert isinstance(router, Router)

    def test_has_name(self) -> None:
        router = setup_manager()
        assert router.name == "call_trainee"

    def test_fresh_instance_each_call(self) -> None:
        r1 = setup_manager()
        r2 = setup_manager()
        assert r1 is not r2

    def test_has_private_chat_filter(self) -> None:
        """Manager router should only handle private chat messages."""
        router = setup_manager()
        assert router.message._handler.filters is not None
        assert len(router.message._handler.filters) > 0

    def test_has_message_outer_middleware(self) -> None:
        router = setup_manager()
        assert len(router.message.outer_middleware) > 0

    def test_has_callback_outer_middleware(self) -> None:
        router = setup_manager()
        assert len(router.callback_query.outer_middleware) > 0
