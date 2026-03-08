"""Topic handlers package — sub-router per flow."""

from aiogram import Router

from call_bot.features.topic.handlers.add_trainee import (
    create_router as create_add_trainee_router,
)
from call_bot.features.topic.handlers.clear import (
    create_router as create_clear_router,
)
from call_bot.features.topic.handlers.monitor import (
    create_router as create_monitor_router,
)
from call_bot.features.topic.handlers.trainee_list import (
    create_router as create_trainee_list_router,
)
from call_bot.features.topic.handlers.upload import (
    create_router as create_upload_router,
)


def register_all(router: Router) -> None:
    """Include all sub-routers."""
    router.include_router(create_upload_router())
    router.include_router(create_clear_router())
    router.include_router(create_add_trainee_router())
    router.include_router(create_trainee_list_router())
    router.include_router(create_monitor_router())
