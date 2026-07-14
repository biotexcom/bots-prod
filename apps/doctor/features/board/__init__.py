"""Doctor board feature — `setup(container)` builds the group-scoped router.

The router is filtered to the configured doctor group(s) and guarded by
`TopicGroupGuard`. WRITERS in a doctor group (D5, owner 2026-07-14): the duty
holders, their nurses, and an active OWNER. Managers stay READ-ONLY — they fail
all three checks and get the plain «нет доступа». An unbound bot (empty registry)
builds a router that matches no chats.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import TYPE_CHECKING

import structlog
from aiogram import Router

from apps.doctor.config import DoctorRegistry
from apps.doctor.repositories.registry_repo import DoctorRegistryRepository
from libs.middleware.feature.topic_group_guard import TopicGroupGuard
from libs.models.enums import ManagerRole
from libs.repositories.protocols import ManagerAuthChecker
from libs.topics.topic_service import GENERAL_THREAD_ID

if TYPE_CHECKING:
    from dishka import AsyncContainer

logger = structlog.get_logger(__name__)


async def setup(container: AsyncContainer) -> Router:
    from apps.doctor.features.board.filters import DoctorGroupFilter
    from apps.doctor.features.board.handlers import create_board_router

    registry: DoctorRegistry = await container.get(DoctorRegistry)

    router = create_board_router()  # name="doctor_board"

    group_filter = DoctorGroupFilter(registry.group_ids())
    router.message.filter(group_filter)
    router.callback_query.filter(group_filter)

    is_allowed = _make_is_allowed(container, registry)
    for group_id in registry.group_ids():
        guard = TopicGroupGuard(
            is_allowed, group_id=group_id, board_topic_id=GENERAL_THREAD_ID
        )
        router.message.outer_middleware(guard)
        router.callback_query.outer_middleware(guard)

    await _bootstrap_boards(container, registry)
    return router


async def _bootstrap_boards(
    container: AsyncContainer, registry: DoctorRegistry
) -> None:
    """Once per doctor group at startup: rename General → «Заключения» and re-post
    the pinned board header. The rename is idempotent; the header is re-posted +
    re-pinned each startup (a benign duplicate, matching the lab board precedent —
    not deduped). A misconfigured group is logged + skipped, never breaking startup."""
    from apps.doctor.features.board.render import force_ru
    from apps.doctor.features.board.templates import DoctorBoardTemplates
    from libs.telegram.group_sender import GroupSender
    from libs.topics.topic_service import TopicService

    topics = await container.get(TopicService)
    sender = await container.get(GroupSender)
    force_ru()
    title = DoctorBoardTemplates.board_topic_title()
    header = DoctorBoardTemplates.board_header()
    for group_id in registry.group_ids():
        try:
            await topics.bootstrap_board(group_id=group_id, board_name=title)
            msg = await sender.send_message(
                group_id,
                message_thread_id=GENERAL_THREAD_ID,
                text=header,
                parse_mode="HTML",
            )
            await sender.pin_chat_message(group_id, msg.message_id)
            logger.info("doctor_board_bootstrapped", group_id=group_id)
        except Exception:
            logger.exception("doctor_board_bootstrap_failed", group_id=group_id)


def _make_is_allowed(
    container: AsyncContainer, registry: DoctorRegistry
) -> Callable[[int, int], Awaitable[bool]]:
    async def is_allowed(chat_id: int, user_id: int) -> bool:
        cfg = registry.config_for(chat_id)
        if cfg is None:
            return False
        if user_id in registry.duty_holder_ids(chat_id):  # duty holders write
            return True
        async with container() as request_container:
            repo = await request_container.get(DoctorRegistryRepository)
            if await repo.is_nurse_of_group(
                group_db_id=cfg.group_db_id, telegram_id=user_id
            ):
                return True  # their nurses write
            checker = await request_container.get(ManagerAuthChecker)
            manager = await checker.get_by_telegram_id(user_id)
        return (  # an active OWNER writes (D5); managers stay read-only
            manager is not None
            and manager.is_active
            and manager.role is ManagerRole.OWNER
        )

    return is_allowed
