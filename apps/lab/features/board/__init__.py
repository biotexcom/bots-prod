"""Lab board feature — `setup(container)` builds the group-scoped router.

The router is filtered to the bound lab group(s) and guarded by `TopicGroupGuard`
(operator-only, board topic = bot cards). An unbound bot (empty registry) builds
a router that matches no chats. `is_allowed` resolves the operator manager from
the container per check and applies `lab_surface_allowed`.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import TYPE_CHECKING

from aiogram import Router

from apps.lab.config import LabConfig
from libs.middleware.feature.topic_group_guard import TopicGroupGuard
from libs.models.enums import ManagerRole
from libs.models.manager import Manager
from libs.repositories.protocols import ManagerAuthChecker

if TYPE_CHECKING:
    from dishka import AsyncContainer


def _legacy_allowed(manager: Manager, lab_id: int) -> bool:
    """Transitional inline of the deleted libs/core/lab_registry.py resolver —
    behaviour-neutral for this commit; Task 10 replaces the whole gate with the
    `lab_partner_operators` whitelist + owner bypass."""
    if manager.role is ManagerRole.OWNER:
        return True
    return manager.role is ManagerRole.LABORATORY and manager.lab_id == lab_id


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
        guard = TopicGroupGuard(
            is_allowed, group_id=cfg.group_id, board_topic_id=cfg.board_topic_id
        )
        router.message.outer_middleware(guard)
        router.callback_query.outer_middleware(guard)

    return router


def _make_is_allowed(
    container: AsyncContainer, registry: dict[int, LabConfig]
) -> Callable[[int, int], Awaitable[bool]]:
    chat_to_lab = {c.group_id: c.lab_id for c in registry.values()}

    async def is_allowed(chat_id: int, user_id: int) -> bool:
        lab_id = chat_to_lab.get(chat_id)
        if lab_id is None:
            return False
        async with container() as request_container:
            checker = await request_container.get(ManagerAuthChecker)
            manager = await checker.get_by_telegram_id(user_id)
        return manager is not None and _legacy_allowed(manager, lab_id)

    return is_allowed
