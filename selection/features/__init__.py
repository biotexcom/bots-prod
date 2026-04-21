"""selection.features — auto-discovered by main.py."""

from aiogram import Router

from selection.features.potential_pipeline import setup as setup_potential


def auto_discover() -> list[Router]:
    """Return every selection feature router."""
    return [setup_potential()]
