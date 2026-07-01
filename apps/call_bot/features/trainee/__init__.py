"""Trainee feature — private chat with access control and callback handlers.

Phase S9: setup() accepts the global ContentFilterMiddleware so register_all
can register any text-input states the trainee feature owns. Today the
trainee surface is callback-only (no FSM text states) -- register_all does
nothing with content_mw. Documented in PM-S9-3.

Phase S5b: forum-topic isolation removed. All trainee interaction happens in
the root DM with a single main message + persistent reply-keyboard. Tab-switch
handlers route between obzvon (this feature) and potential (separate feature).
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import structlog
from aiogram import Router

from libs.middleware.feature.manager_access import ManagerAccessMiddleware
from libs.models.enums import ManagerRole
from libs.telegram.filters import PrivateChatFilter
from libs.templates.manager_access import ManagerAccessTemplates

if TYPE_CHECKING:
    from libs.middleware import ContentFilterMiddleware

logger = structlog.get_logger(__name__)


def setup(content_mw: ContentFilterMiddleware | None = None) -> Router:
    """Create router with access middleware and callback handlers.

    Execution order per update:
      1. Outer middleware (ManagerAccessMiddleware) — access check
      2. Router filter (PrivateChatFilter) — rejects group chats
      3. Handler filters (CommandStart, TraineeAction) — match handler
      4. Handler — business logic
    """
    router = Router(name="call_trainee")

    # 1. Outer middleware (runs first)
    # TRAINEE reaches the dialing surface; OWNER is admitted because this router
    # owns the ONLY /start handler and it delegates a role='owner' user to the qa
    # assistant (handlers/start.py — `qa_handler.enter()`). A denying outer
    # middleware swallows the update (returns None, not UNHANDLED) and this router
    # runs first (PRIORITY -1), so excluding OWNER here blocks the owner's /start
    # from ever reaching its own delegating handler. MANAGER/ACCOUNTANT/LABORATORY
    # stay out — the MED0 #1 lab-operator leak fix is preserved.
    access_mw = ManagerAccessMiddleware(
        no_access_text=ManagerAccessTemplates.no_access,
        deactivated_text=ManagerAccessTemplates.deactivated,
        allowed_roles=frozenset({ManagerRole.TRAINEE, ManagerRole.OWNER}),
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
    from apps.call_bot.features.trainee.handlers import register_all

    register_all(router, content_mw)

    return router
