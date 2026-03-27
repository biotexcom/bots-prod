"""Add girl flow — assembles sub-routers."""

from aiogram import Router

from visa_bot.features.topic.handlers.add_girl.photo import (
    create_router as create_photo_router,
)


def create_router() -> Router:
    """Create add-girl parent router with sub-routers."""
    router = Router(name="visa_add_girl")
    router.include_router(create_photo_router())
    # V4b: router.include_router(create_duplicate_confirm_router())
    # V4b: router.include_router(create_blacklist_restore_router())
    # V4b: router.include_router(create_restore_reason_router())
    return router
