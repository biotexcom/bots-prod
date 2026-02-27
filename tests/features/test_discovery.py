"""Tests for feature auto-discovery via auto_discover()."""

from aiogram import Router

from call_bot.features import auto_discover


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

    def test_exactly_three_routers(self) -> None:
        routers = auto_discover()
        assert len(routers) == 3

    def test_cleanup_would_be_last(self) -> None:
        """Verify PRIORITY ordering: cleanup (if present) comes last."""
        routers = auto_discover()
        names = [r.name for r in routers]
        if "cleanup" in names:
            assert names[-1] == "cleanup"
