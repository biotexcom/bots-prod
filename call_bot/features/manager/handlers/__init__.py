"""Manager handlers — register all sub-routers."""

from aiogram import Router

from call_bot.features.manager.handlers.help import create_help_router
from call_bot.features.manager.handlers.start import create_start_router


def register_all(router: Router) -> None:
    """Include all handler sub-routers.

    Order matters: start_router → help_router → dialog (added in setup()).
    """
    router.include_router(create_start_router())
    router.include_router(create_help_router())
