"""Manager feature — private chat with access control and dialog."""

from aiogram import F, Router
from aiogram.enums import ChatType

from call_bot.features.trainee.dialog import create_dialog
from call_bot.features.trainee.handlers import register_all
from call_bot.features.trainee.templates import AccessTemplates
from libs.middleware import ContentFilterMiddleware
from libs.middleware.feature.manager_access import ManagerAccessMiddleware


def setup() -> Router:
    """Create router with access middleware, content filter, and handlers.

    Sub-router order is critical:
      1. start_router — catches /start
      2. dialog       — ContentFilterMiddleware blocks all other messages
    If dialog is included before start_router, /start will be deleted as junk.

    Root filter restricts router to private chats only. Without it, middleware
    returning None for non-private messages would tell aiogram the event was
    "handled", preventing other routers (topic) from processing it.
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

    # 1. /start handler — MUST be before dialog
    register_all(router)

    # 2. Dialog + ContentFilterMiddleware (blocks junk messages)
    dialog = create_dialog()
    dialog.message.outer_middleware(
        ContentFilterMiddleware(default_msg=AccessTemplates.text_only())
    )
    router.include_router(dialog)

    return router
