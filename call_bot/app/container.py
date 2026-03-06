"""DI container factory."""

from dishka import AsyncContainer, make_async_container

from call_bot.providers import get_all_providers


def create_container() -> AsyncContainer:
    """Create Dishka async container with all providers."""
    return make_async_container(*get_all_providers())
