"""Register all visa topic sub-routers."""

from aiogram import Router

from libs.common.clear_handler import create_clear_router
from visa_bot.features.topic.callbacks import VisaMenuAction, VisaTopicMenuCallback
from visa_bot.features.topic.handlers.add_girl import (
    create_router as create_add_girl_router,
)


def register_all(router: Router) -> None:
    """Include all visa topic sub-routers."""
    router.include_router(create_add_girl_router())

    router.include_router(
        create_clear_router(
            name="visa_topic_clear",
            callback_cls=VisaTopicMenuCallback,
            action_value=VisaMenuAction.CLEAR,
            log_event="visa_messages_cleared",
        )
    )
