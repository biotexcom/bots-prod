"""Tests for feature auto-discovery via auto_discover()."""

from aiogram import Router

from call_bot.features import auto_discover
from call_bot.features.admin_upload import setup as setup_admin
from call_bot.features.manager_dialog import setup as setup_dialog
from call_bot.features.manager_start import setup as setup_start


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
        assert "manager_dialog" in names
        assert "manager_start" in names
        assert "topic" in names

    def test_exactly_four_routers(self) -> None:
        routers = auto_discover()
        assert len(routers) == 4

    def test_cleanup_would_be_last(self) -> None:
        """Verify PRIORITY ordering: cleanup (if present) comes last."""
        routers = auto_discover()
        names = [r.name for r in routers]
        if "cleanup" in names:
            assert names[-1] == "cleanup"

    def test_returns_fresh_instances(self) -> None:
        """Each call to auto_discover creates new router instances."""
        first = auto_discover()
        second = auto_discover()
        for r1, r2 in zip(first, second, strict=True):
            assert r1 is not r2


class TestManagerStartSetup:
    def test_returns_router(self) -> None:
        router = setup_start()
        assert isinstance(router, Router)

    def test_has_name(self) -> None:
        router = setup_start()
        assert router.name == "manager_start"

    def test_fresh_instance_each_call(self) -> None:
        r1 = setup_start()
        r2 = setup_start()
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


class TestManagerDialogSetup:
    def test_fresh_instance_each_call(self) -> None:
        d1 = setup_dialog()
        d2 = setup_dialog()
        assert d1 is not d2
