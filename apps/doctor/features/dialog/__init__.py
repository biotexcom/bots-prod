"""Doctor dialog feature — `setup(container, content_mw)` builds the topic-talk
router (ф5 §4.4).

Same sanctioned deviation from the handlers.md checklist as the lab dialog: NO
`ManagerAccessMiddleware` / `PrivateChatFilter` — this is a GROUP surface, and
access is the board's `TopicGroupGuard` (duty holders + nurses),
attached here exactly like the board router. Included AFTER the board router
(PRIORITY) so the board's callbacks win first-match.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from aiogram import Router

from apps.doctor.config import DoctorRegistry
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
    from apps.doctor.features.board import _make_is_allowed
    from apps.doctor.features.board.filters import DoctorGroupFilter
    from apps.doctor.features.dialog.handlers import create_doctor_dialog_router
    from apps.doctor.features.dialog.runner import build_doctor_batch_runner
    from libs.flows.topic_turns import TopicTurnConductor
    from libs.models.enums import Surface

    registry: DoctorRegistry = await container.get(DoctorRegistry)

    # ф5а: the doctor topic runner drives batched turns off the conductor.
    conductor = await container.get(TopicTurnConductor)
    conductor.register_runner(
        Surface.DOCTOR_OPERATOR, build_doctor_batch_runner(container)
    )

    router = create_doctor_dialog_router()  # name="doctor_dialog"

    group_filter = DoctorGroupFilter(registry.group_ids())
    router.message.filter(group_filter)
    router.callback_query.filter(group_filter)

    is_allowed = _make_is_allowed(container, registry)
    for group_id in registry.group_ids():
        guard = TopicGroupGuard(
            is_allowed,
            group_id=group_id,
            board_topic_id=GENERAL_THREAD_ID,
            # The doctor's groups stay cards-only — the lab's two-rooms concept
            # does not reach this surface. Stated, never inherited.
            general_is_cards_only=True,
        )
        router.message.outer_middleware(guard)
        router.callback_query.outer_middleware(guard)

    if content_mw is not None:
        # The shared idempotent helper — the other brain-dialog consumers
        # register the SAME rule objects, so a later caller is a no-op.
        from libs.flows.brain_dialog import register_content_rules

        register_content_rules(content_mw)

    return router
