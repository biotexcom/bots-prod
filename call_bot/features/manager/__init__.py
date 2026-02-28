"""Manager feature — private chat with access control and dialog."""

from aiogram import F, Router
from aiogram.enums import ChatType

from call_bot.features.manager.dialog import create_dialog
from call_bot.features.manager.handlers import register_all
from call_bot.features.manager.middleware.access import ManagerAccessMiddleware
from call_bot.features.manager.middleware.content_filter import ContentFilterMiddleware


def setup() -> Router:
    """Create router with access middleware, content filter, and handlers.

    Sub-router order is critical:
      1. start_router — catches /start
      2. dialog       — ContentFilterMiddleware blocks all other messages
    If dialog is included before start_router, /start will be deleted as junk.
    """
    router = Router(name="manager")

    # Private chat only — prevents group messages from entering this router
    router.message.filter(F.chat.type == ChatType.PRIVATE)

    # Access gate: blocks non-managers (message + callback_query)
    router.message.outer_middleware(ManagerAccessMiddleware())
    router.callback_query.outer_middleware(ManagerAccessMiddleware())

    # 1. /start handler — MUST be before dialog
    register_all(router)

    # 2. Dialog + ContentFilterMiddleware (blocks junk messages)
    dialog = create_dialog()
    dialog.message.outer_middleware(ContentFilterMiddleware())
    router.include_router(dialog)

    return router
