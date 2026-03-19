"""Shared middleware library."""

from collections.abc import Awaitable, Callable

from aiogram import BaseMiddleware, Bot

from libs.middleware.dialog.content_filter import ContentFilterMiddleware, ContentRule
from libs.middleware.dispatcher.error_handler import TelegramErrorMiddleware
from libs.middleware.dispatcher.lang import LangMiddleware
from libs.middleware.dispatcher.logging_context import LoggingContextMiddleware

type NotifyCallback = Callable[[Bot, Exception, int | None], Awaitable[None]]

__all__ = [
    "ContentFilterMiddleware",
    "ContentRule",
    "LangMiddleware",
    "LoggingContextMiddleware",
    "NotifyCallback",
    "TelegramErrorMiddleware",
    "get_global_middleware",
]


def get_global_middleware(
    notify: NotifyCallback | None = None,
) -> list[BaseMiddleware]:
    """Global middleware in execution order (first = outermost)."""
    return [
        TelegramErrorMiddleware(notify=notify),
        LoggingContextMiddleware(),
        LangMiddleware(),
    ]
