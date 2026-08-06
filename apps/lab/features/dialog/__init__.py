"""Lab dialog feature — `setup(container, content_mw)` builds the composer
router (1d Task 15).

C23 sanctioned deviation from the handlers.md checklist: NO
`ManagerAccessMiddleware` / `PrivateChatFilter` — this is a GROUP surface;
access = the board's `TopicGroupGuard` (operator whitelist + OWNER bypass),
attached here exactly like the board router. Included AFTER the board router
(PRIORITY) so board callbacks/files win first-match (C-Exec-7).
"""

from __future__ import annotations

from itertools import chain
from typing import TYPE_CHECKING

from aiogram import Router

from apps.lab.config import LabConfig
from libs.middleware.feature.topic_group_guard import TopicGroupGuard
from libs.topics.topic_service import GENERAL_THREAD_ID

if TYPE_CHECKING:
    from dishka import AsyncContainer

    from libs.middleware import ContentFilterMiddleware


async def setup(
    container: AsyncContainer,
    content_mw: ContentFilterMiddleware | None = None,
) -> Router:
    # Lazy imports mirror the board feature (circular-import discipline).
    from apps.lab.features.board import _make_is_allowed
    from apps.lab.features.board.filters import LabGroupFilter
    from apps.lab.features.dialog.handlers import create_lab_dialog_router
    from apps.lab.features.dialog.runner import build_lab_batch_runner
    from libs.flows.topic_turns import TopicTurnConductor
    from libs.models.enums import Surface

    registry: dict[int, LabConfig] = await container.get(dict[int, LabConfig])

    # ф5а: the lab topic runner drives batched turns off the conductor.
    conductor = await container.get(TopicTurnConductor)
    conductor.register_runner(Surface.LAB_OPERATOR, build_lab_batch_runner(container))

    router = create_lab_dialog_router()  # name="lab_dialog"

    group_filter = LabGroupFilter(
        frozenset(chain.from_iterable(c.group_ids for c in registry.values()))
    )
    router.message.filter(group_filter)
    router.callback_query.filter(group_filter)

    is_allowed = _make_is_allowed(container, registry)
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
            router.callback_query.outer_middleware(guard)

    if content_mw is not None:
        # Gemini F4: the shared idempotent helper — the potential producer
        # registers the SAME rule objects, so the second caller is a no-op.
        from libs.flows.brain_dialog import register_content_rules

        register_content_rules(content_mw)

    return router
