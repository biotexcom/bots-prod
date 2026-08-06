"""Lab board feature — `setup(container)` builds the group-scoped router.

The router is filtered to the bound lab group(s) and guarded by `TopicGroupGuard`
(operator-only; the General/board thread is BOARD-ONLY since fix-3 §4.19 —
every human message there, text or file, operator included, is deleted with a
transient «write in the girl's topic» hint). An unbound bot (empty registry) builds
a router that matches no chats. `is_allowed` checks the `lab_partner_operators`
whitelist first (1c §4.9 — operators have no managers row), then falls back to
an active-OWNER manager check.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from itertools import chain
from typing import TYPE_CHECKING

import structlog
from aiogram import Router

from apps.lab.config import LabConfig
from libs.core.config import Settings
from libs.middleware.feature.topic_group_guard import TopicGroupGuard
from libs.rooms.roster import RoomRoster
from libs.topics.topic_service import GENERAL_THREAD_ID

if TYPE_CHECKING:
    from dishka import AsyncContainer

logger = structlog.get_logger(__name__)


async def setup(container: AsyncContainer) -> Router:
    # Lazy imports: handlers → services → render live under this very package, so
    # importing them at module top would create a circular import (the package
    # __init__ would pull the services that import this package's render).
    from apps.lab.features.board.filters import LabGroupFilter
    from apps.lab.features.board.handlers import create_board_router
    from apps.lab.features.board.templates import LabTransportMode

    registry: dict[int, LabConfig] = await container.get(dict[int, LabConfig])

    # lab-one §4.18 (G9): say WHICH transport this process has, once, at boot.
    # It is a log line and NOT a hard failure on purpose — the 2026-08-01
    # incident was a dev box silently on the cloud path with big files, and the
    # cure for that is visibility, not a refusal to start.
    settings = await container.get(Settings)
    mode = (
        LabTransportMode.CLOUD
        if not settings.lab.bot_api_base_url
        else LabTransportMode.LOCAL
    )
    logger.info(
        "lab_transport_mode",
        mode=mode.value,
        base_url=settings.lab.bot_api_base_url or None,
    )

    router = create_board_router()  # name="lab_board"

    group_filter = LabGroupFilter(
        frozenset(chain.from_iterable(c.group_ids for c in registry.values()))
    )
    router.message.filter(group_filter)
    router.callback_query.filter(group_filter)

    is_allowed = _make_is_allowed(container, registry)
    for cfg in registry.values():
        # item 13 + fix-3 §4.19: the board lives in General (thread 1); the
        # guard deletes EVERY human message there — General is cards-only.
        # ONE guard per ROOM: a lab listens in two chats now, and each guard
        # only acts on the chat it was built for.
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
            router.callback_query.outer_middleware(guard)

    await _bootstrap_boards(container, registry)
    return router


async def _bootstrap_boards(
    container: AsyncContainer, registry: dict[int, LabConfig]
) -> None:
    """Item 13: once per lab group at startup, rename General → the board name.

    fix-3 §4.18 (item s): the pinned instruction post is GONE. It explained
    buttons the operators press every day, it was re-posted and re-pinned on
    every restart, and it sat above the cards it was explaining. The rename is
    the whole bootstrap now — idempotent, silent. A misconfigured group NEVER
    breaks startup: logged + skipped."""
    from apps.lab.features.board.render import force_lang
    from apps.lab.features.board.templates import BoardTemplates
    from libs.topics.topic_service import TopicService

    topics = await container.get(TopicService)
    for cfg in registry.values():
        for room in cfg.rooms_in_order:
            # Each room's General is named in ITS OWN language (T28).
            force_lang(room.language)
            title = BoardTemplates.board_topic_title()
            try:
                await topics.bootstrap_board(group_id=room.group_id, board_name=title)
                logger.info("lab_board_bootstrapped", group_id=room.group_id)
            except Exception:
                logger.exception("lab_board_bootstrap_failed", group_id=room.group_id)


def _make_is_allowed(
    container: AsyncContainer, registry: dict[int, LabConfig]
) -> Callable[[int, int], Awaitable[bool]]:
    chat_to_lab = {
        room.group_id: c.lab_id for c in registry.values() for room in c.rooms_in_order
    }

    async def is_allowed(chat_id: int, user_id: int) -> bool:
        # T25: a room holds four professions at once, so membership is the
        # ROSTER's union — lab operators, managers/owner, doctors and nurses —
        # resolved in ONE query rather than this feature re-deriving it. The old
        # «operators whitelist + active-OWNER bypass» is the lab-operator and
        # owner rows of that same union, so nobody who was admitted before is
        # refused now.
        lab_id = chat_to_lab.get(chat_id)
        if lab_id is None:
            return False
        async with container() as request_container:
            roster = await request_container.get(RoomRoster)
            return await roster.is_allowed(lab_id, user_id)

    return is_allowed
