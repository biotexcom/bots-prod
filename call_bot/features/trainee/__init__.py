"""Trainee feature — private chat with access control and callback handlers."""

import structlog
from aiogram import Dispatcher, F, Router
from aiogram.enums import ChatType
from dishka import AsyncContainer

from call_bot.features.trainee.handlers import register_all
from call_bot.features.trainee.templates import AccessTemplates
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
    @router.startup()
    async def on_startup(**kwargs: object) -> None:
        from call_bot.services.call_poller import CallPollerService

        dispatcher: Dispatcher = kwargs["dispatcher"]  # type: ignore[assignment]
        container: AsyncContainer = dispatcher["dishka_container"]
        poller = await container.get(CallPollerService)
        await poller.restore_active_pollers()
        logger.info("trainee_startup_complete")

    return router
