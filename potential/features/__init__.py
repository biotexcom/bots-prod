"""potential.features — auto-discovered by main.py."""

from aiogram import Router

from potential.features.potential_pipeline import setup as setup_potential


def auto_discover() -> list[Router]:
    """Return every potential feature router."""
    return [setup_potential()]
