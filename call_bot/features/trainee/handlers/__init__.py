"""Trainee handlers — register all sub-routers.

Phase S9: ContentFilterMiddleware is now a single global instance (created in
main.py::create_dp). The trainee surface is callback-only -- no waiting_input
states, so register_all does NOT register any rules with content_mw. The
parameter is accepted to keep a uniform feature signature for future trainee
text-input flows.

Phase S5c order (CRITICAL):
  1. start_router -- catches /start
  2. tab_switch_callback -- inline-tab callback
  3. batch / card / disposition routers -- callback-only
"""

from __future__ import annotations

from typing import TYPE_CHECKING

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

if TYPE_CHECKING:
    from libs.middleware import ContentFilterMiddleware


def register_all(
    router: Router, content_mw: ContentFilterMiddleware | None = None
) -> None:
    # content_mw intentionally unused — trainee is callback-only (PM-S9-3).
    del content_mw
    router.include_router(create_start_router())
    router.include_router(create_tab_switch_callback_router())
    router.include_router(create_batch_router())
    router.include_router(create_card_router())
    router.include_router(create_disposition_router())
