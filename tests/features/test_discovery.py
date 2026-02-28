"""Tests for feature auto-discovery via auto_discover()."""

from aiogram import Router

from call_bot.features import auto_discover
from call_bot.features.admin_upload import setup as setup_admin
from call_bot.features.manager import setup as setup_manager


class TestAutoDiscover:
    def test_returns_list(self) -> None:
        routers = auto_discover()
        assert isinstance(routers, list)

    def test_all_items_are_routers(self) -> None:
        routers = auto_discover()
        for r in routers:
            assert isinstance(r, Router)

    def test_finds_all_features(self) -> None:
        routers = auto_discover()
        names = [r.name for r in routers]
        assert "admin_upload" in names
        assert "manager" in names
        assert "topic" in names

    def test_exactly_three_routers(self) -> None:
        routers = auto_discover()
        assert len(routers) == 3

    def test_returns_fresh_instances(self) -> None:
        """Each call to auto_discover creates new router instances."""
        first = auto_discover()
        second = auto_discover()
        for r1, r2 in zip(first, second, strict=True):
            assert r1 is not r2


class TestManagerSetup:
    def test_returns_router(self) -> None:
        router = setup_manager()
        assert isinstance(router, Router)

    def test_has_name(self) -> None:
        router = setup_manager()
        assert router.name == "manager"

    def test_fresh_instance_each_call(self) -> None:
        r1 = setup_manager()
        r2 = setup_manager()
        assert r1 is not r2


class TestAdminUploadSetup:
    def test_returns_router(self) -> None:
        router = setup_admin()
        assert isinstance(router, Router)

    def test_has_name(self) -> None:
        router = setup_admin()
        assert router.name == "admin_upload"

    def test_fresh_instance_each_call(self) -> None:
        r1 = setup_admin()
        r2 = setup_admin()
        assert r1 is not r2
