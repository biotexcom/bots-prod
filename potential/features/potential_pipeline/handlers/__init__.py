"""Potential pipeline handlers -- start + list + card sub-routers."""

from aiogram import Router

from potential.features.potential_pipeline.handlers.card import create_card_router
from potential.features.potential_pipeline.handlers.list import create_list_router
from potential.features.potential_pipeline.handlers.start import (
    create_start_router,
)


def register_all(parent: Router) -> None:
    parent.include_router(create_start_router())
    parent.include_router(create_list_router())
    parent.include_router(create_card_router())
