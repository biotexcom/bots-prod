"""Tests for handler auto-discovery via get_all_routers()."""

from aiogram import Router

from call_bot.handlers import get_all_routers


class TestGetAllRouters:
    def test_returns_list(self) -> None:
        routers = get_all_routers()
        assert isinstance(routers, list)

    def test_all_items_are_routers(self) -> None:
        routers = get_all_routers()
        for r in routers:
            assert isinstance(r, Router)

    def test_finds_both_routers(self) -> None:
        routers = get_all_routers()
        names = [r.name for r in routers]
        assert "admin" in names
        assert "manager" in names

    def test_exactly_two_routers(self) -> None:
        routers = get_all_routers()
        assert len(routers) == 2
