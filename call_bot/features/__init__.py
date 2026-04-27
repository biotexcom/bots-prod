"""Feature auto-discovery — finds all routers from feature subpackages."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

from aiogram import Router

from libs.common.discovery import discover_routers

if TYPE_CHECKING:
    from dishka import AsyncContainer

    from libs.middleware import ContentFilterMiddleware

PRIORITY: dict[str, int] = {"call_trainee": -1}


async def auto_discover(
    container: AsyncContainer | None = None,
    content_mw: ContentFilterMiddleware | None = None,
) -> list[Router]:
    """Auto-discover routers from feature subpackages."""
    assert __package__ is not None
    return await discover_routers(
        str(Path(__file__).parent),
        __package__,
        PRIORITY,
        container=container,
        content_mw=content_mw,
    )
