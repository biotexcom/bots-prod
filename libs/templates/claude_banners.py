"""Shared Claude infra banner templates — errors and status."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Final, Literal

import structlog

from libs.core.i18n import _t

logger = structlog.get_logger(__name__)

type ErrorCategory = Literal[
    "server_overloaded",
    "timeout",
    "rate_limit",
    "credit_limit",
    "auth",
    "unknown",
]


@dataclass(frozen=True, slots=True, kw_only=True)
class ClassifiedError:
    """Result of classifying a Claude-process error. Every category routes to
    logger.error → Telegram error topic (claude-sdk-memory design §2.5: errors
    are rare, reaction speed wins); `category` stays as a log field.

    `text` is DERIVED from `category` via `_BANNER_BY_CATEGORY` — a wrong
    text↔category pairing is unrepresentable by construction (the same
    rationale that once derived the deleted `severity` field)."""

    category: ErrorCategory

    @property
    def text(self) -> str:
        """The category's banner, resolved in the manager's language at access
        time (same `_lang_var` context as the render that shows it)."""
        return _BANNER_BY_CATEGORY[self.category]()

    def banner_or(self, fallback: str) -> str:
        """The user banner: the category's shared text, or `fallback` when the
        error is unclassified (the surface's own «could not …» wording)."""
        return fallback if self.category == "unknown" else self.text


def log_claude_error(classified: ClassifiedError, event: str, **fields: object) -> None:
    """ONE choke point for Claude-error logging (design §2.5): always
    logger.error → TelegramErrorHandler → error topic. Kept as a helper so the
    routing rule cannot drift across the three Claude surfaces."""
    logger.error(event, category=classified.category, **fields)


@dataclass(frozen=True, slots=True)
class ClaudeBannerTemplates:
    @staticmethod
    def error_server() -> str:
        return _t(
            ru="⚠️ Сервер временно недоступен.\nПопробуйте через пару минут.",
            uz=(
                "⚠️ Server vaqtincha ishlamayapti.\n"
                "Bir necha daqiqadan keyin urinib ko'ring."
            ),
        )

    @staticmethod
    def error_timeout() -> str:
        return _t(
            ru="⚠️ Claude не ответил.\nПопробуйте ещё раз.",
            uz="⚠️ Claude javob bermadi.\nQaytadan urinib ko'ring.",
        )

    @staticmethod
    def error_limit() -> str:
        return _t(
            ru="⚠️ Лимит запросов исчерпан.\nПопробуйте позже.",
            uz="⚠️ So'rovlar limiti tugadi.\nKeyinroq urinib ko'ring.",
        )

    @staticmethod
    def error_credit_limit() -> str:
        return _t(
            ru="⚠️ Дневной лимит исчерпан.\nСообщите разработчику.",
            uz="⚠️ Kunlik limit tugadi.\nDasturchiga xabar bering.",
        )

    @staticmethod
    def error_auth() -> str:
        return _t(
            ru="⚠️ Технические неполадки.\nСообщите разработчику.",
            uz="⚠️ Texnik nosozlik.\nDasturchiga xabar bering.",
        )

    @staticmethod
    def classify_error(error_text: str) -> ClassifiedError:
        # Order matters — substrings overlap (claude-cli-rework design §5;
        # #3's rate-limit-shaped substrings: stale-flow-buttons-polish design
        # §2.2). #5 auth → #4 credit/usage limit → #1 overloaded → #2 timeout
        # → #3 rate-limit-shaped → else #6.
        low = error_text.lower()
        if any(s in low for s in ("auth", "credential", "api key", "oauth")):
            return ClassifiedError(category="auth")
        if "credit" in low or "usage limit" in low:
            return ClassifiedError(category="credit_limit")
        if "overloaded" in low or "503" in low or "529" in low:
            return ClassifiedError(category="server_overloaded")
        # F2-10: the SDK also phrases it «Request timed out» — the two-word
        # form fell through to the generic fallback banner live.
        if "timeout" in low or "timed out" in low:
            return ClassifiedError(category="timeout")
        if any(s in low for s in ("rate limit", "rate_limit", "ratelimit", "429")):
            return ClassifiedError(category="rate_limit")
        return ClassifiedError(category="unknown")

    @staticmethod
    def retry_message(attempt_info: str) -> str:
        return _t(
            ru=f"⏳ Повторная попытка ({attempt_info}), подождите...",
            uz=f"⏳ Qayta urinish ({attempt_info}), kuting...",
        )

    @staticmethod
    def compacting_message() -> str:
        return _t(
            ru="🔄 Контекст сжимается, подождите...",
            uz="🔄 Kontekst siqilmoqda, kuting...",
        )


# ONE source of the text↔category pairing (referenced by ClassifiedError.text).
# `unknown` maps to the generic server banner only as a safety net — every
# user-facing read goes through banner_or(), which substitutes the surface's
# own fallback for `unknown` (drift-locked in test_claude_banners.py).
_BANNER_BY_CATEGORY: Final[dict[ErrorCategory, Callable[[], str]]] = {
    "server_overloaded": ClaudeBannerTemplates.error_server,
    "timeout": ClaudeBannerTemplates.error_timeout,
    "rate_limit": ClaudeBannerTemplates.error_limit,
    "credit_limit": ClaudeBannerTemplates.error_credit_limit,
    "auth": ClaudeBannerTemplates.error_auth,
    "unknown": ClaudeBannerTemplates.error_server,
}
