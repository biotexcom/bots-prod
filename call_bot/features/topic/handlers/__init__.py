"""Topic handlers package — sub-router per flow."""

from aiogram import Router

from call_bot.features.topic.callbacks import TopicMenuCallback
from call_bot.features.topic.handlers.add_trainee import (
    create_router as create_add_trainee_router,
)
from call_bot.features.topic.handlers.trainee_list import (
    create_router as create_trainee_list_router,
)
from call_bot.features.topic.handlers.upload import (
    create_router as create_upload_router,
)
from libs.common.clear_handler import create_clear_router


def register_all(router: Router) -> None:
    """Include all sub-routers."""
    router.include_router(create_upload_router())
    router.include_router(
        create_clear_router(
            name="call_topic_clear",
            callback_cls=TopicMenuCallback,
            action_value="clear",
            log_event="call_messages_cleared",
        )
    )
    router.include_router(create_add_trainee_router())
    router.include_router(create_trainee_list_router())
