"""Shared router scoping for the lab's three feature setups.

Board, dialog and rooms all cut their router down to the lab's own chats
(`LabGroupFilter`) and hang ONE `TopicGroupGuard` per ROOM — a lab listens in
two chats now, and each guard only acts on the chat it was built for. The block
was born in the board's `setup()`, copied twice (dialog at T27, rooms at T35),
and extracted here when the dry gate flagged the third copy (rule of three).

The mirror's router carries no callback handlers, so `with_callbacks=False`
keeps it exactly as wide as it was — message-only.
"""

from __future__ import annotations

from itertools import chain
from typing import TYPE_CHECKING

from libs.middleware.feature.topic_group_guard import TopicGroupGuard
from libs.topics.topic_service import GENERAL_THREAD_ID

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable

    from aiogram import Router

    from apps.lab.config import LabConfig


def scope_router_to_lab_rooms(
    router: Router,
    registry: dict[int, LabConfig],
    is_allowed: Callable[[int, int], Awaitable[bool]],
    *,
    with_callbacks: bool = True,
) -> None:
    """Filter the router to the lab's chats and guard every room on it."""
    # Lazy import mirrors the feature setups' circular-import discipline: the
    # board package __init__ pulls services that import this package tree.
    from apps.lab.features.board.filters import LabGroupFilter

    group_filter = LabGroupFilter(
        frozenset(chain.from_iterable(c.group_ids for c in registry.values()))
    )
    router.message.filter(group_filter)
    if with_callbacks:
        router.callback_query.filter(group_filter)
    for cfg in registry.values():
        for room in cfg.rooms_in_order:
            guard = TopicGroupGuard(
                is_allowed,
                group_id=room.group_id,
                board_topic_id=GENERAL_THREAD_ID,
                # queue §12: a room is a shared workplace — General is where the
                # operator, the manager and the doctor talk, not a noticeboard.
                general_is_cards_only=False,
            )
            router.message.outer_middleware(guard)
            if with_callbacks:
                router.callback_query.outer_middleware(guard)
