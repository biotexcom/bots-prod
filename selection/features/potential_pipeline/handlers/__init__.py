"""Selection pipeline handlers."""

from aiogram import Router

from selection.features.potential_pipeline.handlers.start import (
    create_start_router,
)


def register_all(parent: Router) -> None:
    parent.include_router(create_start_router())
