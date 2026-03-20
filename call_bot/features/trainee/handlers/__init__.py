"""Trainee handlers — register all sub-routers."""

from aiogram import Router

from call_bot.features.trainee.handlers.batch import create_batch_router
from call_bot.features.trainee.handlers.card import create_card_router
from call_bot.features.trainee.handlers.start import create_start_router


def register_all(router: Router) -> None:
    """Include all handler sub-routers.

    Order matters: start_router first (catches /start),
    then batch (on_understood, on_back, on_new_batch),
    then card (on_contact, on_call, on_retry).
    """
    router.include_router(create_start_router())
    router.include_router(create_batch_router())
    router.include_router(create_card_router())
