"""Visa topic feature — menu in forum topic."""

import structlog
from aiogram import Bot, Router

from libs.common.provide_menu import delete_menu, provide_menu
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
    menu_msg_id: int | None = None

    @router.startup()
    async def on_startup(bot: Bot, **_: object) -> None:
        nonlocal menu_msg_id
        menu_msg_id = await provide_menu(
            bot,
            group_id=settings.visa.topic_group_id,
            thread_id=settings.visa.topic_thread_id,
            header=MenuTemplates.header(),
            keyboard=build_menu_keyboard(),
            log_prefix="visa",
        )
        logger.info("visa_topic_startup_complete", menu_msg_id=menu_msg_id)

    @router.shutdown()
    async def on_shutdown(bot: Bot, **_: object) -> None:
        await delete_menu(
            bot,
            group_id=settings.visa.topic_group_id,
            msg_id=menu_msg_id,
            log_prefix="visa",
        )

    return router
