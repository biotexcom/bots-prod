"""Lab board feature — `setup(container)` builds the group-scoped router.

The router is filtered to the bound lab group(s) and guarded by `TopicGroupGuard`
(operator-only; on the General/board thread bot cards + operator TEXT pass —
text flows to the general-Q&A dialog (C9) — while stray files are deleted). An
unbound bot (empty registry) builds
a router that matches no chats. `is_allowed` checks the `lab_partner_operators`
whitelist first (1c §4.9 — operators have no managers row), then falls back to
an active-OWNER manager check.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import TYPE_CHECKING

import structlog
from aiogram import Router

from apps.lab.config import LabConfig
from apps.lab.repositories.lab_partners_repo import LabPartnersRepository
from libs.middleware.feature.topic_group_guard import TopicGroupGuard
from libs.models.enums import ManagerRole
from libs.repositories.protocols import ManagerAuthChecker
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

    registry: dict[int, LabConfig] = await container.get(dict[int, LabConfig])

    router = create_board_router()  # name="lab_board"

    group_filter = LabGroupFilter(frozenset(c.group_id for c in registry.values()))
    router.message.filter(group_filter)
    router.callback_query.filter(group_filter)

    is_allowed = _make_is_allowed(container, registry)
    for cfg in registry.values():
        # item 13: the board lives in General (thread 1); the guard rejects stray
        # files there (cards only) while general Q&A text falls through to dialog.
        guard = TopicGroupGuard(
            is_allowed,
            group_id=cfg.group_id,
            board_topic_id=GENERAL_THREAD_ID,
            board_files_pass=True,
        )
        router.message.outer_middleware(guard)
        router.callback_query.outer_middleware(guard)

    await _bootstrap_boards(container, registry)
    return router


async def _bootstrap_boards(
    container: AsyncContainer, registry: dict[int, LabConfig]
) -> None:
    """Item 13: once per lab group at startup, rename General → the board name and
    (re)post the pinned board header into thread 1. Idempotent (a rename is a no-op
    when unchanged; a re-posted header each restart is benign for a low-restart
    lab). A misconfigured group NEVER breaks startup — logged + skipped."""
    from apps.lab.features.board.render import force_uz
    from apps.lab.features.board.templates import BoardTemplates
    from libs.telegram.group_sender import GroupSender
    from libs.topics.topic_service import TopicService

    topics = await container.get(TopicService)
    sender = await container.get(GroupSender)
    force_uz()
    title = BoardTemplates.board_topic_title()
    header = BoardTemplates.board_header()
    for cfg in registry.values():
        try:
            await topics.bootstrap_board(group_id=cfg.group_id, board_name=title)
            msg = await sender.send_message(
                cfg.group_id,
                message_thread_id=GENERAL_THREAD_ID,
                text=header,
                parse_mode="HTML",
            )
            await sender.pin_chat_message(cfg.group_id, msg.message_id)
            logger.info("lab_board_bootstrapped", group_id=cfg.group_id)
        except Exception:
            logger.exception("lab_board_bootstrap_failed", group_id=cfg.group_id)


def _make_is_allowed(
    container: AsyncContainer, registry: dict[int, LabConfig]
) -> Callable[[int, int], Awaitable[bool]]:
    chat_to_lab = {c.group_id: c.lab_id for c in registry.values()}

    async def is_allowed(chat_id: int, user_id: int) -> bool:
        # 1c §4.9: operator auth = the lab_partner_operators whitelist (the
        # `laboratory` manager role is retired) + an active-OWNER bypass.
        lab_id = chat_to_lab.get(chat_id)
        if lab_id is None:
            return False
        async with container() as request_container:
            repo = await request_container.get(LabPartnersRepository)
            if await repo.is_operator(user_id, lab_id):
                return True
            checker = await request_container.get(ManagerAuthChecker)
            manager = await checker.get_by_telegram_id(user_id)
        return (
            manager is not None
            and manager.is_active
            and manager.role is ManagerRole.OWNER
        )

    return is_allowed
