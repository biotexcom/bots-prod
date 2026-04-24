"""Trainee feature — private chat with access control and callback handlers.

Phase S5b: forum-topic isolation removed. All trainee interaction happens in
the root DM with a single main message + persistent reply-keyboard. Tab-switch
handlers route between obzvon (this feature) and potential (separate feature).
"""

import structlog
from aiogram import Router

from libs.middleware.feature.manager_access import ManagerAccessMiddleware
from libs.telegram.filters import PrivateChatFilter
from libs.templates.manager_access import ManagerAccessTemplates

logger = structlog.get_logger(__name__)


def setup() -> Router:
    """Create router with access middleware and callback handlers.

    Execution order per update:
      1. Outer middleware (ManagerAccessMiddleware) — access check
      2. Router filter (PrivateChatFilter) — rejects group chats
      3. Handler filters (CommandStart, TraineeAction) — match handler
      4. Handler — business logic
    """
    router = Router(name="call_trainee")

    # 1. Outer middleware (runs first)
    access_mw = ManagerAccessMiddleware(
        no_access_text=ManagerAccessTemplates.no_access,
        deactivated_text=ManagerAccessTemplates.deactivated,
        data_key="trainee",
    )
    router.message.outer_middleware(access_mw)
    router.callback_query.outer_middleware(access_mw)

    # 2. Router filters (runs after outer middleware)
    private = PrivateChatFilter()
    router.message.filter(private)
    router.callback_query.filter(private)

    # Lazy import of handlers — avoids a circular import where TabRenderCoordinator
    # (in services/) imports features/trainee/render_batch which would otherwise
    # trigger handlers/__init__.py → tab_switch_callback → coordinator.
    from call_bot.features.trainee.handlers import register_all

    register_all(router)

    return router
