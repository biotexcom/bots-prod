"""Trainee feature — private chat with access control and callback handlers."""

import structlog
from aiogram import F, Router
from aiogram.enums import ChatType

from call_bot.features.trainee.handlers import register_all
from call_bot.features.trainee.templates import AccessTemplates
from libs.config import get_settings
from libs.middleware.feature.manager_access import ManagerAccessMiddleware

logger = structlog.get_logger(__name__)


def setup() -> Router:
    """Create router with access middleware and callback handlers.

    Execution order per update:
      1. Outer middleware (ManagerAccessMiddleware) — access check
      2. Router filter (PRIVATE only) — rejects group chats
      3. Handler filters (CommandStart, TraineeAction) — match handler
      4. Handler — business logic
    """
    router = Router(name="call_trainee")

    # 1. Outer middleware (runs first)
    access_mw = ManagerAccessMiddleware(
        no_access_text=AccessTemplates.no_access,
        deactivated_text=AccessTemplates.deactivated,
        data_key="trainee",
    )
    router.message.outer_middleware(access_mw)
    router.callback_query.outer_middleware(access_mw)

    # 2. Router filters (runs after outer middleware)
    router.message.filter(F.chat.type == ChatType.PRIVATE)
    router.callback_query.filter(F.message.chat.type == ChatType.PRIVATE)

    # Handlers: start (no content filter), batch + card (with content filter)
    register_all(router)

    # --- Lifecycle ---
    settings = get_settings()

    if settings.debug:
        from call_bot.dev_hooks import register_seeds_hook_handler

        register_seeds_hook_handler(router, settings)

    @router.startup()
    async def on_startup(**kwargs: object) -> None:
        logger.info("trainee_startup_complete")

    return router
