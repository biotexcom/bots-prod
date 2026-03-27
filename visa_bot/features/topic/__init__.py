"""Visa topic feature — menu in forum topic."""

import structlog
from aiogram import Router

from libs.common.provide_menu import register_menu_hooks
from libs.config import get_settings
from libs.middleware import ContentFilterMiddleware, ContentRule
from libs.middleware.feature.topic_access import TopicAccessMiddleware
from libs.models.enums import ManagerRole
from libs.templates.topic import TopicTemplates
from visa_bot.features.topic.handlers import register_all
from visa_bot.features.topic.menu import build_menu_keyboard
from visa_bot.features.topic.states import VisaTopicSG
from visa_bot.features.topic.templates import AddGirlTemplates, MenuTemplates

logger = structlog.get_logger(__name__)


def setup() -> Router:
    """Create router with topic handlers, access + content filter middleware."""
    settings = get_settings()
    router = Router(name="visa_topic")
    if settings.visa.topic_group_id is None or settings.visa.topic_thread_id is None:
        logger.info("visa_topic_skipped", reason="topic not configured")
        return router

    # 1. TopicAccessMiddleware — filters by group_id + thread_id, checks role
    topic_mw = TopicAccessMiddleware(
        group_id=settings.visa.topic_group_id,
        thread_id=settings.visa.topic_thread_id,
        allowed_roles=frozenset({ManagerRole.OWNER}),
        no_access_text=TopicTemplates.no_access,
    )
    router.message.outer_middleware(topic_mw)
    router.callback_query.outer_middleware(topic_mw)

    # 2. ContentFilterMiddleware — block non-photo in waiting_passport_photo state
    _passport_state = VisaTopicSG.waiting_passport_photo.state
    assert _passport_state is not None
    content_mw = ContentFilterMiddleware(
        default_msg=TopicTemplates.use_menu_buttons(),
        rules={
            _passport_state: ContentRule(
                frozenset({"photo", "document"}),
                AddGirlTemplates.invalid_document(),
            ),
        },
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
