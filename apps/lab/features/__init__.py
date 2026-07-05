"""apps.lab.features — auto-discovered by main.py lifespan."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

from aiogram import Router

from libs.core.discovery import discover_routers

if TYPE_CHECKING:
    from dishka import AsyncContainer

    from libs.middleware import ContentFilterMiddleware

# lab_dialog AFTER lab_board — board callbacks/files win first-match (1d).
PRIORITY: dict[str, int] = {"lab_board": 0, "lab_dialog": 1}


async def auto_discover(
    container: AsyncContainer | None = None,
    content_mw: ContentFilterMiddleware | None = None,
) -> list[Router]:
    """Return every lab feature router (currently: lab_board)."""
    assert __package__ is not None
    return await discover_routers(
        str(Path(__file__).parent),
        __package__,
        PRIORITY,
        container=container,
        content_mw=content_mw,
    )
