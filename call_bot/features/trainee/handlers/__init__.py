"""Manager handlers — register all sub-routers."""

from aiogram import Router

from call_bot.features.trainee.handlers.start import create_start_router


def register_all(router: Router) -> None:
    """Include all handler sub-routers.

    Order matters: start_router → dialog (added in setup()).
    """
    router.include_router(create_start_router())
