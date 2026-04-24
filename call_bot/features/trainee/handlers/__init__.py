"""Trainee handlers — register all sub-routers.

Phase S5c order (CRITICAL):
  1. start_router — catches /start (must precede ContentFilter so /start
     is not blocked).
  2. tab_switch_callback — inline-tab callback (TabSwitch.filter()).
     Order is irrelevant for callback handlers (no filter conflict with
     content-filter, which only inspects messages), but registering it
     near the top mirrors S5b precedent.
  3. batch/card/disposition routers with ContentFilterMiddleware.

S5c removed the F.text-based tab_switch_to_{obzvon,potential} routers —
the inline anchor delivers a CallbackQuery instead of a chat message.
"""

from aiogram import Router

from call_bot.features.trainee.handlers.batch import create_batch_router
from call_bot.features.trainee.handlers.card import create_card_router
from call_bot.features.trainee.handlers.disposition import (
    create_disposition_router,
)
from call_bot.features.trainee.handlers.start import create_start_router
from call_bot.features.trainee.handlers.tab_switch_callback import (
    create_tab_switch_callback_router,
)
from libs.middleware import ContentFilterMiddleware
from libs.templates.content_filter import ContentFilterTemplates


def register_all(router: Router) -> None:
    router.include_router(create_start_router())
    router.include_router(create_tab_switch_callback_router())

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
