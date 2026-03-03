"""Topic handlers package — sub-router per flow."""

from aiogram import Router

from call_bot.features.topic.errors import topic_error_handler
from call_bot.features.topic.handlers.add_manager import (
    create_router as create_add_manager_router,
)
from call_bot.features.topic.handlers.clear import (
    create_router as create_clear_router,
)
from call_bot.features.topic.handlers.managers import (
    create_router as create_managers_router,
)
from call_bot.features.topic.handlers.upload import (
    create_router as create_upload_router,
)


def register_all(router: Router) -> None:
    """Include all sub-routers and register error handler on parent."""
    router.include_router(create_upload_router())
    router.include_router(create_clear_router())
    router.include_router(create_add_manager_router())
    router.include_router(create_managers_router())
    router.errors.register(topic_error_handler)
