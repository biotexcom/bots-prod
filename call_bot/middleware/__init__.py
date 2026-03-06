"""Global middleware -- explicit ordered list."""

from aiogram import BaseMiddleware

from call_bot.middleware.error_handler import TelegramErrorMiddleware
from call_bot.middleware.lang import LangMiddleware
from call_bot.middleware.logging_context import LoggingContextMiddleware


def get_global_middleware() -> list[BaseMiddleware]:
    """Global middleware in execution order (first = outermost)."""
    return [
        TelegramErrorMiddleware(),
        LoggingContextMiddleware(),
        LangMiddleware(),
    ]
