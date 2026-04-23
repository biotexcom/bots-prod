"""Trainee handlers — register all sub-routers.

Phase S5b order (CRITICAL — see handlers.md + PM-S5b-4):
  1. start_router — catches /start
  2. tab_switch_to_obzvon — catches F.text in {📞 Обзвон, 📞 Qo'ng'iroqlar}
     BEFORE ContentFilterMiddleware can block the tap.
  3. batch/card/disposition routers with ContentFilterMiddleware.

Onboarding router was dropped in S5b (direct batch render on /start).
"""

from aiogram import Router

from call_bot.features.trainee.handlers.batch import create_batch_router
from call_bot.features.trainee.handlers.card import create_card_router
from call_bot.features.trainee.handlers.disposition import (
    create_disposition_router,
)
from call_bot.features.trainee.handlers.start import create_start_router
from call_bot.features.trainee.handlers.tab_switch_to_obzvon import (
    create_tab_switch_to_obzvon_router,
)
from libs.middleware import ContentFilterMiddleware
from libs.templates.content_filter import ContentFilterTemplates


def register_all(router: Router) -> None:
    router.include_router(create_start_router())
    router.include_router(create_tab_switch_to_obzvon_router())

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
