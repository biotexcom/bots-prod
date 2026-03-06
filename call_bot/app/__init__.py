"""App assembly — factory functions for bot components."""

from call_bot.app.bot import create_bot
from call_bot.app.container import create_container
from call_bot.app.dispatcher import create_dispatcher
from call_bot.app.prod import on_shutdown, on_startup

__all__ = [
    "create_bot",
    "create_container",
    "create_dispatcher",
    "on_shutdown",
    "on_startup",
]
