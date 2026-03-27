"""Visa topic feature — menu in forum topic."""

import structlog
from aiogram import Router

from libs.common.provide_menu import register_menu_hooks
from libs.config import get_settings
from libs.middleware import ContentFilterMiddleware
from libs.middleware.feature.topic_access import TopicAccessMiddleware
from libs.models.enums import ManagerRole
from libs.templates.topic import TopicTemplates
from visa_bot.features.topic.handlers import register_all
from visa_bot.features.topic.menu import build_menu_keyboard
from visa_bot.features.topic.templates import MenuTemplates

logger = structlog.get_logger(__name__)


def setup() -> Router:
    """Create router with topic handlers, access + content filter middleware."""
    settings = get_settings()
    assert settings.visa.topic_group_id is not None
    assert settings.visa.topic_thread_id is not None
    router = Router(name="visa_topic")

    # 1. TopicAccessMiddleware — filters by group_id + thread_id, checks role
    topic_mw = TopicAccessMiddleware(
        group_id=settings.visa.topic_group_id,
        thread_id=settings.visa.topic_thread_id,
        allowed_roles=frozenset({ManagerRole.OWNER}),
        no_access_text=TopicTemplates.no_access,
    )
    router.message.outer_middleware(topic_mw)
    router.callback_query.outer_middleware(topic_mw)

    # 2. ContentFilterMiddleware — block all messages (V3: no FSM rules)
    content_mw = ContentFilterMiddleware(
        default_msg=TopicTemplates.use_menu_buttons(),
        rules={},
    )
    router.message.outer_middleware(content_mw)

    # 3. Register handlers
    register_all(router)

    # --- Lifecycle ---
    register_menu_hooks(
        router,
        group_id=settings.visa.topic_group_id,
        thread_id=settings.visa.topic_thread_id,
        header=MenuTemplates.header(),
        keyboard=build_menu_keyboard(),
        log_prefix="visa",
    )

    return router
