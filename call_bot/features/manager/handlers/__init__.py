"""Manager handlers — register all sub-routers."""

from aiogram import Router

from call_bot.features.manager.handlers.start import create_start_router


def register_all(router: Router) -> None:
    """Include all handler sub-routers."""
    router.include_router(create_start_router())
