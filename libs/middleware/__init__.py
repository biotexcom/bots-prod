"""Shared middleware library."""

from aiogram import BaseMiddleware

from libs.middleware.dialog.content_filter import ContentFilterMiddleware, ContentRule
from libs.middleware.dispatcher.behaviour_log import (
    BehaviourLogMiddleware,
    ContactResolver,
)
from libs.middleware.dispatcher.error_handler import TelegramErrorMiddleware
from libs.middleware.dispatcher.lang import LangMiddleware
from libs.middleware.dispatcher.logging_context import LoggingContextMiddleware
from libs.middleware.dispatcher.throttle import ThrottleMiddleware

__all__ = [
    "BehaviourLogMiddleware",
    "ContactResolver",
    "ContentFilterMiddleware",
    "ContentRule",
    "LangMiddleware",
    "LoggingContextMiddleware",
    "TelegramErrorMiddleware",
    "ThrottleMiddleware",
    "get_global_middleware",
]


def get_global_middleware(
    resolve_open_contact: ContactResolver | None = None,
) -> list[BaseMiddleware]:
    """Global middleware in execution order (first = outermost).

    `BehaviourLogMiddleware` is LAST → on `dp.update.outer_middleware` above
    `ThrottleMiddleware`, capturing every (incl. spam) click. The resolver is
    injected by the composition root so `libs/` imports no feature code; when
    None (e.g. MemoryStorage tests) no contact_id is bound.
    """
    return [
        TelegramErrorMiddleware(),
        LoggingContextMiddleware(),
        LangMiddleware(),
        BehaviourLogMiddleware(resolve_open_contact),
    ]
