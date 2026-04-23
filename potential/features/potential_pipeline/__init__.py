"""Potential pipeline feature — candidate list + cards in the Потенциальные tab.

Reacts to `💎 Потенциальные` reply-keyboard taps (tab_switch_to_potential.py)
to render the candidate list into the chat's single main message.
"""

from __future__ import annotations

from aiogram import Router

from libs.middleware.feature.manager_access import ManagerAccessMiddleware
from libs.models.enums import ManagerRole
from libs.telegram.filters import PrivateChatFilter
from libs.templates.manager_access import ManagerAccessTemplates
from potential.features.potential_pipeline.handlers import register_all


def setup() -> Router:
    """Create the potential-pipeline router with access middleware + private filter."""
    router = Router(name="potential_pipeline")

    access_mw = ManagerAccessMiddleware(
        no_access_text=ManagerAccessTemplates.no_access,
        deactivated_text=ManagerAccessTemplates.deactivated,
        allowed_roles=frozenset({ManagerRole.TRAINEE}),
        data_key="trainee",
    )
    router.message.outer_middleware(access_mw)
    router.callback_query.outer_middleware(access_mw)

    private = PrivateChatFilter()
    router.message.filter(private)
    router.callback_query.filter(private)

    register_all(router)
    return router
