"""Potential pipeline feature — registers handlers for '⭐ Потенциальные' topic."""

from __future__ import annotations

from typing import TYPE_CHECKING

from aiogram import Router

from libs.middleware.feature.manager_access import ManagerAccessMiddleware
from libs.models.enums import ManagerRole
from libs.telegram.filters import PrivateChatFilter, TopicFilter
from libs.templates.manager_access import ManagerAccessTemplates
from potential.features.potential_pipeline.handlers import register_all
from potential.repositories.redis_potential_session import RedisPotentialSession

if TYPE_CHECKING:
    from dishka import AsyncContainer


async def setup(container: "AsyncContainer") -> Router:
    """Create the potential-pipeline router with the full security stack."""
    session = await container.get(RedisPotentialSession)

    router = Router(name="potential_pipeline")

    access_mw = ManagerAccessMiddleware(
        no_access_text=ManagerAccessTemplates.no_access,
        deactivated_text=ManagerAccessTemplates.deactivated,
        allowed_roles=frozenset({ManagerRole.TRAINEE}),
        data_key="trainee",
    )
    router.message.outer_middleware(access_mw)
    router.callback_query.outer_middleware(access_mw)

    # PM-S4b-1: PrivateChatFilter FIRST — it short-circuits cheaply on
    # group chat events so TopicFilter (which hits Redis) isn't called.
    private = PrivateChatFilter()
    topic = TopicFilter(reader=session.get_thread_id)
    router.message.filter(private)
    router.message.filter(topic)
    router.callback_query.filter(private)
    router.callback_query.filter(topic)

    register_all(router)
    return router
