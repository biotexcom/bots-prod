"""Trainee handlers — register all sub-routers.

Phase S9: ContentFilterMiddleware is now a single global instance (created in
main.py::create_dp). Phase S52 adds AddContactSG.waiting_phone — first
text-input state in trainee feature.

Phase S5c order (CRITICAL):
  1. start_router -- catches /start
  2. tab_switch_callback -- inline-tab callback
  3. add_contact -- phone check before webapp
  4. batch / card / disposition routers -- callback-only
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from aiogram import Router

from apps.call_bot.features.trainee.handlers.add_contact import (
    create_add_contact_router,
)
from apps.call_bot.features.trainee.handlers.batch import create_batch_router
from apps.call_bot.features.trainee.handlers.card import create_card_router
from apps.call_bot.features.trainee.handlers.disposition import (
    create_disposition_router,
)
from apps.call_bot.features.trainee.handlers.start import create_start_router
from apps.call_bot.features.trainee.handlers.tab_switch_callback import (
    create_tab_switch_callback_router,
)
from apps.call_bot.features.trainee.states import AddContactSG
from libs.templates.content_filter import ContentFilterTemplates

if TYPE_CHECKING:
    from libs.middleware import ContentFilterMiddleware


def register_all(
    router: Router, content_mw: ContentFilterMiddleware | None = None
) -> None:
    if content_mw is not None:
        from libs.middleware import ContentRule

        state_key = AddContactSG.waiting_phone.state
        assert state_key is not None
        content_mw.register(
            state_key,
            ContentRule(
                allowed=frozenset({"text"}),
                error_msg=ContentFilterTemplates.send_text,
            ),
        )
    router.include_router(create_start_router())
    router.include_router(create_tab_switch_callback_router())
    router.include_router(create_add_contact_router())
    router.include_router(create_batch_router())
    router.include_router(create_card_router())
    router.include_router(create_disposition_router())
