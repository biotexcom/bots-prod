"""Trainee feature — private chat with access control and callback handlers.

Phase S1b note: TopicFilter isolation (filter events to the '📞 Обзвон' topic
only) will land in a later phase once we wire container access to setup().
For now, the /start handler creates/reuses the topic and sends onboarding
into it — callback events from within the topic flow back here correctly.
"""

import structlog
from aiogram import Router

from call_bot.features.trainee.handlers import register_all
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

    # Handlers: start (no content filter), batch + card (with content filter)
    register_all(router)

    return router
