"""The rooms feature — who gets in, and what reaches the other room.

Two halves, one router. MEMBERSHIP: the invite link is a join-REQUEST link, so
nobody walks in — every arrival is checked against the roster and is either
approved and tagged or declined, which is why the link can be handed out freely.
THE MIRROR (T35): every human message is carried into the twin room, and the
handler then hands the message on with `SkipHandler` so the board and the dialog
still get it.

This router runs FIRST (`PRIORITY` 0) and carries the same group filter and
per-room `TopicGroupGuard` the board and dialog routers do — the mirror must
never copy words the guard would have refused, and the guard is also what drops
bot-authored messages before the mirror could echo its own output.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from aiogram import Router

from apps.lab.config import LabConfig
from apps.lab.features.rooms.join import create_rooms_router
from apps.lab.features.wiring import scope_router_to_lab_rooms

if TYPE_CHECKING:
    from dishka import AsyncContainer

__all__ = ["create_rooms_router", "setup"]


async def setup(container: AsyncContainer) -> Router:
    """Feature entrypoint (`auto_discover`) — join requests + the mirror."""
    # Lazy imports mirror the board/dialog features (circular-import discipline).
    from apps.lab.features.board import _make_is_allowed
    from apps.lab.features.rooms.handlers import create_room_mirror_router

    registry: dict[int, LabConfig] = await container.get(dict[int, LabConfig])

    router = create_rooms_router()  # name="lab_rooms"
    router.include_router(create_room_mirror_router())

    # `with_callbacks=False`: the mirror carries no callback handlers — this
    # keeps the router exactly as wide as it was, message-only.
    scope_router_to_lab_rooms(
        router, registry, _make_is_allowed(container, registry), with_callbacks=False
    )
    return router
