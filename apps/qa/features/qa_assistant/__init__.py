from __future__ import annotations

from typing import TYPE_CHECKING

from aiogram import Router

from apps.qa.features.qa_assistant.handlers import register_all
from libs.middleware.feature.manager_access import ManagerAccessMiddleware
from libs.models.enums import ManagerRole
from libs.telegram.filters import PrivateChatFilter
from libs.templates.manager_access import ManagerAccessTemplates

if TYPE_CHECKING:
    from libs.middleware.dialog.content_filter import ContentFilterMiddleware


def setup(content_mw: ContentFilterMiddleware | None = None) -> Router:
    router = Router(name="qa_assistant")

    access_mw = ManagerAccessMiddleware(
        no_access_text=ManagerAccessTemplates.no_access,
        deactivated_text=ManagerAccessTemplates.deactivated,
        allowed_roles=frozenset(
            {ManagerRole.TRAINEE, ManagerRole.OWNER, ManagerRole.MANAGER}
        ),
        data_key="trainee",
    )
    router.message.outer_middleware(access_mw)
    router.callback_query.outer_middleware(access_mw)

    private = PrivateChatFilter()
    router.message.filter(private)
    router.callback_query.filter(private)

    register_all(router, content_mw)
    return router
