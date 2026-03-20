"""Trainee feature — private chat with access control and callback handlers."""

from aiogram import F, Router
from aiogram.enums import ChatType

from call_bot.features.trainee.handlers import register_all
from call_bot.features.trainee.templates import AccessTemplates
from libs.middleware.feature.manager_access import ManagerAccessMiddleware


def setup() -> Router:
    """Create router with access middleware and callback handlers.

    Root filter restricts router to private chats only.

    Sub-router order is critical:
      1. start_router (+ batch/card) — catches /start and callbacks
      2. content_filter_router — ContentFilterMiddleware blocks all other messages
    If content filter is on the parent router, /start would be blocked too
    (outer middleware runs before handler filters).
    """
    router = Router(name="trainee")
    router.message.filter(F.chat.type == ChatType.PRIVATE)
    router.callback_query.filter(F.message.chat.type == ChatType.PRIVATE)

    # Access gate: blocks non-managers (message + callback_query)
    access_mw = ManagerAccessMiddleware(
        no_access_text=AccessTemplates.no_access,
        deactivated_text=AccessTemplates.deactivated,
        data_key="trainee",
    )
    router.message.outer_middleware(access_mw)
    router.callback_query.outer_middleware(access_mw)

    # Handlers: start (no content filter), batch + card (with content filter)
    register_all(router)

    return router
