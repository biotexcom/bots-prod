"""Transient-network retry for outgoing Telegram calls (fix-1, F2-38 + доп).

ONE aiogram SESSION middleware under every `bot.*` call: a connection reset
or 5xx on an IDEMPOTENT call (edits / deletes / pins / callback answers /
reads) is retried a couple of times with a short backoff, so a stale
connection never costs a visible render (all four live 2026-07-22 failures
were edit-class). SEND-class methods are deliberately NOT retried here — a
retried send after an ambiguous network death can duplicate a confirm
screen; their retry story is the idempotent-posting resume
(architecture.md invariant) or a flow-owned re-check.

`TelegramRetryAfter` (429) is NEVER handled here — flood control belongs to
`GroupSender`'s queue alone. `TelegramEntityTooLarge` (413) subclasses
`TelegramNetworkError` but is a hard failure — the predicate excludes it.

Registered at the ONE Bot construction site (`libs/providers/infra.py`).
Registry row: `tests/test_rule_guards_drift.py::_EXTERNAL_RETRY_REGISTRY`.
Benign overlap: lab intake wraps get_file/download in its own stamina
mini-retry (`lab_intake_service._download_with_retries`) — both are narrow
and short; keep both.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import stamina
import structlog
from aiogram.client.session.middlewares.base import BaseRequestMiddleware
from aiogram.exceptions import (
    TelegramEntityTooLarge,
    TelegramNetworkError,
    TelegramServerError,
)

if TYPE_CHECKING:
    from aiogram import Bot
    from aiogram.client.session.middlewares.base import (
        NextRequestMiddlewareType,
    )
    from aiogram.methods import Response, TelegramMethod
    from aiogram.methods.base import TelegramType

logger = structlog.get_logger(__name__)

# Idempotent-class API methods by wire name: a repeat after an ambiguous
# network death changes nothing the first attempt didn't already change.
# Sends/creates are DELIBERATELY absent (double-post hazard, F2-38 scope).
RETRYABLE_API_METHODS: frozenset[str] = frozenset(
    {
        "editMessageText",
        "editMessageCaption",
        "editMessageReplyMarkup",
        "editMessageMedia",
        "deleteMessage",
        "deleteMessages",
        "pinChatMessage",
        "unpinChatMessage",
        "answerCallbackQuery",
        "getFile",
        "editForumTopic",
        "deleteForumTopic",
    }
)

RETRY_ATTEMPTS = 3  # 1 initial try + 2 retries (owner: «пару раз», F2-38)
WAIT_INITIAL_S = 0.5
WAIT_MAX_S = 2.0
WAIT_JITTER_S = 0.5
TIMEOUT_S = 10.0


def _is_transient(exc: BaseException) -> bool:
    """Retryable = network reset / 5xx. Never 413 (a hard failure that
    subclasses the network error) — and RetryAfter is not in these types."""
    if isinstance(exc, TelegramEntityTooLarge):
        return False
    return isinstance(exc, TelegramNetworkError | TelegramServerError)


class TelegramTransientRetryMiddleware(BaseRequestMiddleware):
    """Session-level transient retry for idempotent Telegram calls."""

    async def __call__(
        self,
        make_request: NextRequestMiddlewareType[TelegramType],
        bot: Bot,
        method: TelegramMethod[TelegramType],
    ) -> Response[TelegramType]:
        api_method = method.__api_method__
        if api_method not in RETRYABLE_API_METHODS:
            return await make_request(bot, method)
        attempt = 0
        async for ctx in stamina.retry_context(
            on=_is_transient,
            attempts=RETRY_ATTEMPTS,
            timeout=TIMEOUT_S,
            wait_initial=WAIT_INITIAL_S,
            wait_max=WAIT_MAX_S,
            wait_jitter=WAIT_JITTER_S,
        ):
            with ctx:
                attempt += 1
                if attempt > 1:
                    logger.warning(
                        "telegram_transient_retry",
                        api_method=api_method,
                        attempt=attempt,
                    )
                return await make_request(bot, method)
        raise AssertionError("unreachable — retry_context returns or raises")
