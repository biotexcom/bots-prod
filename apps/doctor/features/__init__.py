"""apps.doctor.features — auto-discovered by main.py lifespan."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

from aiogram import Router

from libs.core.discovery import discover_routers

if TYPE_CHECKING:
    from dishka import AsyncContainer

    from libs.middleware import ContentFilterMiddleware

PRIORITY: dict[str, int] = {"doctor_board": 0, "doctor_dialog": 1}


async def auto_discover(
    container: AsyncContainer | None = None,
    content_mw: ContentFilterMiddleware | None = None,
) -> list[Router]:
    """Return every doctor feature router (board first, then the topic dialog —
    the board's callbacks must win first-match)."""
    assert __package__ is not None
    return await discover_routers(
        str(Path(__file__).parent),
        __package__,
        PRIORITY,
        container=container,
        content_mw=content_mw,
    )
