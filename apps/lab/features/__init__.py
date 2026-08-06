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
# T29: `lab_rooms` handles only `chat_join_request`, which no other lab router
# claims, so its position is about readability rather than first-match — it runs
# BEFORE anybody is in the room at all.
PRIORITY: dict[str, int] = {"lab_rooms": 0, "lab_board": 1, "lab_dialog": 2}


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
