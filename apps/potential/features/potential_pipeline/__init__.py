"""Potential pipeline feature -- candidate list + cards in the Потенциальные tab.

Phase S9: setup() forwards content_mw to register_all so the 24
<state, ContentRule> registrations happen at startup.

S5c removed the per-feature tab-switch text handler. Tab switches arrive as
TabSwitch CallbackData on the trainee router; the TabRenderCoordinator
fetches a list page from this feature's services and writes it into the
chat's single main message.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from aiogram import Router

from apps.potential.features.potential_pipeline.handlers import register_all
from libs.middleware.feature.manager_access import ManagerAccessMiddleware
from libs.models.enums import ManagerRole
from libs.telegram.filters import PrivateChatFilter
from libs.templates.manager_access import ManagerAccessTemplates

if TYPE_CHECKING:
    from libs.middleware import ContentFilterMiddleware


def setup(content_mw: ContentFilterMiddleware | None = None) -> Router:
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

    register_all(router, content_mw)
    return router
