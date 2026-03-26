"""Feature auto-discovery — finds all routers from feature subpackages."""

from pathlib import Path

from aiogram import Router

from libs.common.discovery import discover_routers

PRIORITY: dict[str, int] = {"call_trainee": -1}


def auto_discover() -> list[Router]:
    """Auto-discover routers from feature subpackages."""
    return discover_routers(str(Path(__file__).parent), __package__, PRIORITY)
