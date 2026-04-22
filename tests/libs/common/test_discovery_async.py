"""discover_routers: 4-combo introspection coverage."""

from __future__ import annotations

import sys
import textwrap
from collections.abc import Iterator
from pathlib import Path
from unittest.mock import MagicMock

import pytest

from libs.common.discovery import discover_routers


def _write_feature(root: Path, name: str, body: str) -> None:
    pkg = root / name
    pkg.mkdir()
    (pkg / "__init__.py").write_text(textwrap.dedent(body))


@pytest.fixture
def features_pkg(tmp_path: Path) -> Iterator[tuple[str, Path]]:
    """Fixture writes a fake feature package root + cleans sys.modules on exit.

    Tests that use this fixture should NOT reuse the package name `feats`
    elsewhere — Python caches imports in sys.modules globally.
    """
    pkg_root = tmp_path / "feats"
    pkg_root.mkdir()
    (pkg_root / "__init__.py").write_text("")
    sys.path.insert(0, str(tmp_path))
    try:
        yield "feats", pkg_root
    finally:
        sys.path.remove(str(tmp_path))
        for mod in list(sys.modules):
            if mod == "feats" or mod.startswith("feats."):
                del sys.modules[mod]


async def test_sync_setup_no_args(features_pkg: tuple[str, Path]) -> None:
    pkg_name, pkg_root = features_pkg
    _write_feature(
        pkg_root,
        "a",
        """
        from aiogram import Router
        def setup():
            return Router(name='a')
        """,
    )
    container = MagicMock()
    routers = await discover_routers(
        str(pkg_root),
        pkg_name,
        {"a": 0},
        container=container,
    )
    assert [r.name for r in routers] == ["a"]


async def test_sync_setup_with_container_arg(features_pkg: tuple[str, Path]) -> None:
    pkg_name, pkg_root = features_pkg
    _write_feature(
        pkg_root,
        "b",
        """
        from aiogram import Router
        def setup(container):
            r = Router(name='b')
            r._captured = container
            return r
        """,
    )
    container = MagicMock()
    routers = await discover_routers(
        str(pkg_root),
        pkg_name,
        {"b": 0},
        container=container,
    )
    assert routers[0]._captured is container  # type: ignore[attr-defined]


async def test_async_setup_no_args(features_pkg: tuple[str, Path]) -> None:
    pkg_name, pkg_root = features_pkg
    _write_feature(
        pkg_root,
        "c",
        """
        from aiogram import Router
        async def setup():
            return Router(name='c')
        """,
    )
    container = MagicMock()
    routers = await discover_routers(
        str(pkg_root),
        pkg_name,
        {"c": 0},
        container=container,
    )
    assert [r.name for r in routers] == ["c"]


async def test_async_setup_with_container_arg(features_pkg: tuple[str, Path]) -> None:
    pkg_name, pkg_root = features_pkg
    _write_feature(
        pkg_root,
        "d",
        """
        from aiogram import Router
        async def setup(container):
            r = Router(name='d')
            r._captured = container
            return r
        """,
    )
    container = MagicMock()
    routers = await discover_routers(
        str(pkg_root),
        pkg_name,
        {"d": 0},
        container=container,
    )
    assert routers[0]._captured is container  # type: ignore[attr-defined]


async def test_priority_sorts_ascending(features_pkg: tuple[str, Path]) -> None:
    pkg_name, pkg_root = features_pkg
    for letter in ("x", "y", "z"):
        _write_feature(
            pkg_root,
            letter,
            f"""
            from aiogram import Router
            def setup():
                return Router(name='{letter}')
            """,
        )
    container = MagicMock()
    routers = await discover_routers(
        str(pkg_root),
        pkg_name,
        {"z": -1, "x": 0, "y": 5},
        container=container,
    )
    assert [r.name for r in routers] == ["z", "x", "y"]


async def test_empty_package_returns_empty_list(tmp_path: Path) -> None:
    """Per §S4b.skill.18 test-quality — empty package → empty list."""
    empty_pkg = tmp_path / "empty_feats"
    empty_pkg.mkdir()
    (empty_pkg / "__init__.py").write_text("")
    sys.path.insert(0, str(tmp_path))
    try:
        routers = await discover_routers(str(empty_pkg), "empty_feats", {})
    finally:
        sys.path.remove(str(tmp_path))
        sys.modules.pop("empty_feats", None)
    assert routers == []


async def test_non_package_module_skipped(features_pkg: tuple[str, Path]) -> None:
    """Plain .py modules (not packages) must be skipped by discover_routers."""
    pkg_name, pkg_root = features_pkg
    (pkg_root / "stray.py").write_text(
        "from aiogram import Router\ndef setup():\n    return Router(name='stray')\n",
    )
    _write_feature(
        pkg_root,
        "real",
        """
        from aiogram import Router
        def setup():
            return Router(name='real')
        """,
    )
    container = MagicMock()
    routers = await discover_routers(
        str(pkg_root),
        pkg_name,
        {"real": 0},
        container=container,
    )
    assert [r.name for r in routers] == ["real"]


async def test_missing_priority_logs_warning(
    features_pkg: tuple[str, Path],
) -> None:
    """PM-S4b-7: router.name not in priority → WARNING log via structlog."""
    from structlog.testing import capture_logs

    pkg_name, pkg_root = features_pkg
    _write_feature(
        pkg_root,
        "orphan",
        """
        from aiogram import Router
        def setup():
            return Router(name='orphan')
        """,
    )
    container = MagicMock()
    with capture_logs() as captured:
        await discover_routers(
            str(pkg_root),
            pkg_name,
            {},
            container=container,
        )
    events = [e.get("event") for e in captured]
    assert "router_missing_priority" in events
    warning = next(e for e in captured if e.get("event") == "router_missing_priority")
    assert warning["router"] == "orphan"
    assert warning["package"] == pkg_name


async def test_priority_present_no_warning(
    features_pkg: tuple[str, Path],
) -> None:
    """No warning when priority dict includes the router name."""
    from structlog.testing import capture_logs

    pkg_name, pkg_root = features_pkg
    _write_feature(
        pkg_root,
        "happy",
        """
        from aiogram import Router
        def setup():
            return Router(name='happy')
        """,
    )
    container = MagicMock()
    with capture_logs() as captured:
        await discover_routers(
            str(pkg_root),
            pkg_name,
            {"happy": 0},
            container=container,
        )
    events = [e.get("event") for e in captured]
    assert "router_missing_priority" not in events
