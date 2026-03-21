"""Shared middleware library."""

from aiogram import BaseMiddleware

from libs.middleware.dialog.content_filter import ContentFilterMiddleware, ContentRule
from libs.middleware.dispatcher.error_handler import TelegramErrorMiddleware
from libs.middleware.dispatcher.lang import LangMiddleware
from libs.middleware.dispatcher.logging_context import LoggingContextMiddleware

__all__ = [
    "ContentFilterMiddleware",
    "ContentRule",
    "LangMiddleware",
    "LoggingContextMiddleware",
    "TelegramErrorMiddleware",
    "get_global_middleware",
]


def get_global_middleware() -> list[BaseMiddleware]:
    """Global middleware in execution order (first = outermost)."""
    return [
        TelegramErrorMiddleware(),
        LoggingContextMiddleware(),
        LangMiddleware(),
    ]
