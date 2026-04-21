"""Selection provider auto-discovery — mirrors call_bot/providers pattern."""

from pathlib import Path

from dishka import Provider

from libs.common.discovery import discover_providers


def get_all_providers() -> list[Provider]:
    """Auto-discover Provider subclasses from all modules in this package."""
    return discover_providers(str(Path(__file__).parent), __package__)
