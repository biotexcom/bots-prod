"""Add trainee flow — multi-step FSM handlers."""

from aiogram import Router

from call_bot.features.topic.handlers.add_trainee.get_email import (
    create_router as create_email_router,
)
from call_bot.features.topic.handlers.add_trainee.get_id import (
    create_router as create_id_router,
)
from call_bot.features.topic.handlers.add_trainee.get_passport import (
    create_router as create_passport_router,
)
from call_bot.features.topic.handlers.add_trainee.get_password import (
    create_router as create_password_router,
)
from call_bot.features.topic.handlers.add_trainee.get_pseudonym import (
    create_router as create_pseudonym_router,
)
from call_bot.features.topic.handlers.add_trainee.get_sip import (
    create_router as create_sip_router,
)


def create_router() -> Router:
    """Create add-trainee router with all step sub-routers."""
    router = Router(name="topic_add_trainee")
    router.include_router(create_id_router())
    router.include_router(create_passport_router())
    router.include_router(create_pseudonym_router())
    router.include_router(create_email_router())
    router.include_router(create_password_router())
    router.include_router(create_sip_router())
    return router
