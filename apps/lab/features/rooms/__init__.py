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

from itertools import chain
from typing import TYPE_CHECKING

from aiogram import Router

from apps.lab.config import LabConfig
from apps.lab.features.rooms.join import create_rooms_router
from libs.middleware.feature.topic_group_guard import TopicGroupGuard
from libs.topics.topic_service import GENERAL_THREAD_ID

if TYPE_CHECKING:
    from dishka import AsyncContainer

__all__ = ["create_rooms_router", "setup"]


async def setup(container: AsyncContainer) -> Router:
    """Feature entrypoint (`auto_discover`) — join requests + the mirror."""
    # Lazy imports mirror the board/dialog features (circular-import discipline).
    from apps.lab.features.board import _make_is_allowed
    from apps.lab.features.board.filters import LabGroupFilter
    from apps.lab.features.rooms.handlers import create_room_mirror_router

    registry: dict[int, LabConfig] = await container.get(dict[int, LabConfig])

    router = create_rooms_router()  # name="lab_rooms"
    router.include_router(create_room_mirror_router())

    group_filter = LabGroupFilter(
        frozenset(chain.from_iterable(c.group_ids for c in registry.values()))
    )
    router.message.filter(group_filter)

    is_allowed = _make_is_allowed(container, registry)
    for cfg in registry.values():
        for room in cfg.rooms_in_order:
            router.message.outer_middleware(
                TopicGroupGuard(
                    is_allowed,
                    group_id=room.group_id,
                    board_topic_id=GENERAL_THREAD_ID,
                    # queue §12: General is where the operator, the manager and
                    # the doctor talk — not a noticeboard.
                    general_is_cards_only=False,
                )
            )
    return router
