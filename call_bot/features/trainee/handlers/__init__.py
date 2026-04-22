"""Trainee handlers — register all sub-routers."""

from aiogram import Router

from call_bot.features.trainee.handlers.batch import create_batch_router
from call_bot.features.trainee.handlers.card import create_card_router
from call_bot.features.trainee.handlers.disposition import (
    create_disposition_router,
)
from call_bot.features.trainee.handlers.onboarding import (
    create_onboarding_router,
)
from call_bot.features.trainee.handlers.start import create_start_router
from libs.middleware import ContentFilterMiddleware
from libs.templates.content_filter import ContentFilterTemplates


def register_all(router: Router) -> None:
    """Include all handler sub-routers.

    Order matters: start_router first (catches /start),
    then onboarding (catches "Далее →"),
    then batch and card with ContentFilterMiddleware
    (blocks stray text/photo messages).
    """
    router.include_router(create_start_router())
    router.include_router(create_onboarding_router())

    content_mw = ContentFilterMiddleware(
        default_msg=ContentFilterTemplates.use_menu_buttons(),
    )

    batch_router = create_batch_router()
    batch_router.message.outer_middleware(content_mw)
    router.include_router(batch_router)

    card_router = create_card_router()
    card_router.message.outer_middleware(content_mw)
    router.include_router(card_router)

    disposition_router = create_disposition_router()
    disposition_router.message.outer_middleware(content_mw)
    router.include_router(disposition_router)
